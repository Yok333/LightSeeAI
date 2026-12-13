// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Media.Imaging;

namespace LightSeeAI.Catalog;

/// <summary>Resultado de una limpieza de la caché.</summary>
public sealed record CacheCleanupResult(int Deleted, int Kept, long BytesBefore, long BytesAfter);

/// <summary>
/// Miniaturas ya rotadas y reducidas, guardadas en disco. La clave incluye la fecha
/// del archivo, así que una foto editada genera una miniatura nueva.
/// Un índice de texto guarda de qué archivo salió cada miniatura, para poder borrar
/// las que ya no sirven y para respetar el tope de tamaño.
/// </summary>
public static class ThumbnailCache
{
    private const long DefaultMaxBytes = 2L * 1024 * 1024 * 1024;

    /// <summary>Una miniatura sin registro se borra solo si tiene más de este tiempo.</summary>
    private static readonly TimeSpan UnknownFileGrace = TimeSpan.FromMinutes(1);

    private static readonly object Gate = new();
    private static readonly UTF8Encoding IndexEncoding = new(encoderShouldEmitUTF8Identifier: false);

    private static string? _rootOverride;
    private static DateTime _lastCleanupUtc = DateTime.MinValue;

    public static string DefaultRoot { get; } = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LightSeeAI", "thumbs");

    public static string Root => _rootOverride ?? DefaultRoot;

    /// <summary>Tope de tamaño en disco. Al pasarlo se borran las miniaturas más viejas.</summary>
    public static long MaxBytes { get; internal set; } = DefaultMaxBytes;

    private static string IndexPath => Path.Combine(Root, "index.tsv");

    /// <summary>Cambia la carpeta de la caché; se usa en las pruebas.</summary>
    internal static void UseRootForTest(string? path) => _rootOverride = path;

    public static string PathFor(string source)
    {
        string key;
        try
        {
            var info = new FileInfo(source);
            key = $"{source.ToLowerInvariant()}|{info.Length}|{info.LastWriteTimeUtc.Ticks}";
        }
        catch
        {
            key = source.ToLowerInvariant();
        }

        byte[] hash = SHA1.HashData(Encoding.UTF8.GetBytes(key));
        return Path.Combine(Root, Convert.ToHexString(hash)[..20] + ".jpg");
    }

    public static bool Exists(string source) => File.Exists(PathFor(source));

    public static bool TryLoad(string source, out BitmapSource? bitmap)
    {
        bitmap = null;

        string path = PathFor(source);
        if (!File.Exists(path)) return false;

        try
        {
            byte[] bytes = File.ReadAllBytes(path);

            var image = new BitmapImage();
            using (var stream = new MemoryStream(bytes))
            {
                image.BeginInit();
                image.CacheOption = BitmapCacheOption.OnLoad;
                image.StreamSource = stream;
                image.EndInit();
            }

            image.Freeze();
            if (image.PixelWidth < 16 || image.PixelHeight < 16)
            {
                File.Delete(path);
                return false;
            }

            bitmap = image;
            return true;
        }
        catch
        {
            try { File.Delete(path); } catch { /* el archivo puede estar en uso */ }
            return false;
        }
    }

    public static void Save(string source, BitmapSource bitmap)
    {
        try
        {
            Directory.CreateDirectory(Root);

            string path = PathFor(source);
            var encoder = new JpegBitmapEncoder { QualityLevel = 88 };
            encoder.Frames.Add(BitmapFrame.Create(bitmap));

            using (var stream = File.Create(path))
            {
                encoder.Save(stream);
            }

            Remember(source, Path.GetFileNameWithoutExtension(path));
        }
        catch
        {
            // Sin caché se sigue trabajando: la miniatura ya está en memoria.
        }
    }

    /// <summary>
    /// Borra las miniaturas cuyo archivo de origen ya no existe o cambió, y si el total
    /// pasa el tope, borra las más viejas hasta quedar debajo.
    /// </summary>
    public static CacheCleanupResult Cleanup()
    {
        lock (Gate)
        {
            try
            {
                var result = CleanupCore();
                _lastCleanupUtc = DateTime.UtcNow;
                return result;
            }
            catch
            {
                return new CacheCleanupResult(0, 0, 0, 0);
            }
        }
    }

    /// <summary>Limpia solo si pasó el intervalo; sirve para no repetir el barrido.</summary>
    public static CacheCleanupResult? CleanupIfDue(TimeSpan interval)
    {
        lock (Gate)
        {
            if (DateTime.UtcNow - _lastCleanupUtc < interval) return null;
        }

        return Cleanup();
    }

    private static CacheCleanupResult CleanupCore()
    {
        Directory.CreateDirectory(Root);

        var index = ReadIndex();

        var files = new Dictionary<string, FileInfo>(StringComparer.OrdinalIgnoreCase);
        long before = 0;

        foreach (string path in Directory.EnumerateFiles(Root, "*.jpg"))
        {
            var info = new FileInfo(path);
            files[Path.GetFileNameWithoutExtension(path)] = info;
            before += info.Length;
        }

        var kept = new Dictionary<string, SourceStamp>(StringComparer.OrdinalIgnoreCase);
        int deleted = 0;

        foreach (var (key, info) in files)
        {
            if (!index.TryGetValue(key, out var stamp))
            {
                // Sin registro no se puede comprobar el origen: se borra si ya es vieja.
                if (DateTime.UtcNow - info.LastWriteTimeUtc > UnknownFileGrace)
                {
                    if (TryDelete(info.FullName)) deleted++;
                }

                continue;
            }

            if (IsStale(stamp))
            {
                if (TryDelete(info.FullName)) deleted++;
                continue;
            }

            kept[key] = stamp;
        }

        long total = kept.Keys.Sum(key => files[key].Length);

        if (total > MaxBytes)
        {
            long target = (long)(MaxBytes * 0.8);

            foreach (var info in kept.Keys.Select(key => files[key]).OrderBy(f => f.LastWriteTimeUtc).ToList())
            {
                if (total <= target) break;

                if (TryDelete(info.FullName))
                {
                    total -= info.Length;
                    deleted++;
                }

                kept.Remove(Path.GetFileNameWithoutExtension(info.Name));
            }
        }

        WriteIndex(kept);
        return new CacheCleanupResult(deleted, kept.Count, before, total);
    }

    private static void Remember(string source, string key)
    {
        try
        {
            var info = new FileInfo(source);
            string line = string.Join('\t',
                key,
                Clean(source),
                info.Length.ToString(CultureInfo.InvariantCulture),
                info.LastWriteTimeUtc.Ticks.ToString(CultureInfo.InvariantCulture));

            lock (Gate)
            {
                Directory.CreateDirectory(Root);
                File.AppendAllText(IndexPath, line + Environment.NewLine, IndexEncoding);
            }
        }
        catch
        {
            // Sin registro la miniatura funciona; solo no se podrá limpiar con precisión.
        }
    }

    private static Dictionary<string, SourceStamp> ReadIndex()
    {
        var map = new Dictionary<string, SourceStamp>(StringComparer.OrdinalIgnoreCase);

        try
        {
            if (!File.Exists(IndexPath)) return map;

            foreach (string line in File.ReadLines(IndexPath, IndexEncoding))
            {
                string[] parts = line.Split('\t');
                if (parts.Length < 4) continue;
                if (!long.TryParse(parts[2], NumberStyles.Integer, CultureInfo.InvariantCulture, out long length)) continue;
                if (!long.TryParse(parts[3], NumberStyles.Integer, CultureInfo.InvariantCulture, out long ticks)) continue;

                map[parts[0]] = new SourceStamp(parts[1], length, ticks);
            }
        }
        catch
        {
            // Índice roto: queda vacío y la limpieza tratará las miniaturas como sueltas.
        }

        return map;
    }

    private static void WriteIndex(Dictionary<string, SourceStamp> kept)
    {
        string temp = IndexPath + ".tmp";

        var lines = kept.Select(pair => string.Join('\t',
            pair.Key,
            Clean(pair.Value.Path),
            pair.Value.Length.ToString(CultureInfo.InvariantCulture),
            pair.Value.Ticks.ToString(CultureInfo.InvariantCulture)));

        File.WriteAllLines(temp, lines, IndexEncoding);
        File.Move(temp, IndexPath, overwrite: true);
    }

    private static bool IsStale(SourceStamp stamp)
    {
        try
        {
            var info = new FileInfo(stamp.Path);
            return !info.Exists || info.Length != stamp.Length || info.LastWriteTimeUtc.Ticks != stamp.Ticks;
        }
        catch
        {
            return true;
        }
    }

    private static bool TryDelete(string path)
    {
        try
        {
            File.Delete(path);
            return true;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>Una ruta con tabuladores rompería el índice.</summary>
    private static string Clean(string path) => path.Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');

    private readonly record struct SourceStamp(string Path, long Length, long Ticks);
}
