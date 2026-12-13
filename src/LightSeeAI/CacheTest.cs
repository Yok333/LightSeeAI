// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Globalization;
using System.IO;
using System.Text;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LightSeeAI.Catalog;

namespace LightSeeAI;

/// <summary>
/// Prueba de la limpieza de la caché: borra entradas de fotos que faltan o cambiaron
/// y respeta el tope de tamaño. Usa una carpeta temporal propia.
/// </summary>
public static class CacheTest
{
    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int RunClean(string? textPath)
    {
        var result = ThumbnailCache.Cleanup();

        var text = new StringBuilder();
        text.AppendLine("cache       " + ThumbnailCache.Root);
        text.AppendLine("borradas    " + result.Deleted);
        text.AppendLine("conservadas " + result.Kept);
        text.AppendLine(string.Format(CultureInfo.InvariantCulture,
            "antes       {0:F1} MB", result.BytesBefore / 1024.0 / 1024.0));
        text.AppendLine(string.Format(CultureInfo.InvariantCulture,
            "despues     {0:F1} MB", result.BytesAfter / 1024.0 / 1024.0));
        text.AppendLine(string.Format(CultureInfo.InvariantCulture,
            "tope        {0:F0} MB", ThumbnailCache.MaxBytes / 1024.0 / 1024.0));

        if (textPath is not null) File.WriteAllText(textPath, text.ToString());
        return 0;
    }

    public static int Run(string? textPath)
    {
        Log.Clear();
        _failures = 0;

        string work = Path.Combine(Path.GetTempPath(), "lightseeai-cachetest");
        string cache = Path.Combine(Path.GetTempPath(), "lightseeai-cachetest-cache");

        long previousLimit = ThumbnailCache.MaxBytes;
        ThumbnailCache.UseRootForTest(cache);

        try
        {
            DeleteFolder(work);
            DeleteFolder(cache);
            Directory.CreateDirectory(work);
            Directory.CreateDirectory(cache);

            var photos = new List<string>();
            for (int i = 0; i < 12; i++)
            {
                string path = Path.Combine(work, $"IMG_{i:00}.jpg");
                CreateJpeg(path, 400, 300, i * 18);
                photos.Add(path);
            }

            // Las rutas de caché se calculan antes de tocar los archivos.
            var cachePaths = photos.Select(ThumbnailCache.PathFor).ToList();

            Index(photos);
            int cachedAtStart = CountJpegs();
            long bytesAtStart = Bytes();

            Log.AppendLine("carpeta     " + work);
            Log.AppendLine("cache       " + cache);
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "inicio      {0} miniaturas, {1:F0} KB", cachedAtStart, bytesAtStart / 1024.0));
            Log.AppendLine();

            // 1. Dos fotos borradas del disco.
            File.Delete(photos[0]);
            File.Delete(photos[1]);

            var afterMissing = ThumbnailCache.Cleanup();
            Check("foto borrada: limpia", afterMissing.Deleted == 2 && CountJpegs() == 10,
                $"borradas {afterMissing.Deleted}, quedan {CountJpegs()}");
            Check("foto borrada: archivo fuera", !File.Exists(cachePaths[0]) && !File.Exists(cachePaths[1]),
                "la miniatura de la foto que falta ya no está");
            Check("foto válida: se conserva", File.Exists(cachePaths[11]),
                Path.GetFileName(cachePaths[11]));

            // 2. Dos fotos editadas (otro tamaño y otra fecha).
            CreateJpeg(photos[2], 640, 480, 40);
            CreateJpeg(photos[3], 640, 480, 80);

            var afterChanged = ThumbnailCache.Cleanup();
            Check("foto cambiada: limpia", afterChanged.Deleted == 2,
                $"borradas {afterChanged.Deleted} de 2 cambiadas");
            Check("foto cambiada: archivo fuera", !File.Exists(cachePaths[2]) && !File.Exists(cachePaths[3]),
                "las miniaturas viejas ya no están");

            var repetitions = ThumbnailCache.Cleanup();
            Check("segunda pasada: nada", repetitions.Deleted == 0,
                $"borradas {repetitions.Deleted}");

            // 3. Se vuelven a indexar las 10 que quedan.
            var alive = photos.Where(File.Exists).ToList();
            Index(alive);

            int cachedBeforeCap = CountJpegs();
            long bytesBeforeCap = Bytes();

            // 4. Tope a la mitad: se borran las más viejas hasta quedar debajo.
            ThumbnailCache.MaxBytes = Math.Max(1024, bytesBeforeCap / 2);
            var afterCap = ThumbnailCache.Cleanup();
            long bytesAfterCap = Bytes();

            Check("tope: recorta", bytesAfterCap <= ThumbnailCache.MaxBytes,
                string.Format(CultureInfo.InvariantCulture,
                    "{0:F0} KB antes, {1:F0} KB después, tope {2:F0} KB",
                    bytesBeforeCap / 1024.0, bytesAfterCap / 1024.0, ThumbnailCache.MaxBytes / 1024.0));
            Check("tope: borra algo", afterCap.Deleted > 0, $"borradas {afterCap.Deleted} de {cachedBeforeCap}");
            Check("tope: no vacía todo", CountJpegs() > 0, $"quedan {CountJpegs()}");

            var afterCapAgain = ThumbnailCache.Cleanup();
            Check("tope: estable", afterCapAgain.Deleted == 0, $"borradas {afterCapAgain.Deleted}");

            ThumbnailCache.MaxBytes = previousLimit;

            // 5. El índice quedó consistente: sin fotos perdidas, 0 borradas.
            var final = ThumbnailCache.Cleanup();
            Check("índice: consistente", final.Deleted == 0, $"borradas {final.Deleted}");

            Log.AppendLine();
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "fin         {0} miniaturas, {1:F0} KB", CountJpegs(), Bytes() / 1024.0));
        }
        catch (Exception ex)
        {
            Log.AppendLine("ERROR  " + ex);
            _failures++;
        }
        finally
        {
            ThumbnailCache.MaxBytes = previousLimit;
            ThumbnailCache.UseRootForTest(null);
            DeleteFolder(work);
            DeleteFolder(cache);
        }

        Log.AppendLine();
        Log.AppendLine(_failures == 0 ? "resultado   todo pasa" : $"resultado   {_failures} fallo(s)");

        if (textPath is not null) File.WriteAllText(textPath, Log.ToString());

        return _failures == 0 ? 0 : 1;
    }

    private static void Index(IEnumerable<string> photos)
    {
        foreach (string path in photos)
        {
            ThumbnailBuilder.EnsureCached(path, CancellationToken.None);
        }
    }

    private static void Check(string name, bool ok, string detail)
    {
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(28) + detail);
        if (!ok) _failures++;
    }

    private static void CreateJpeg(string path, int width, int height, int tint)
    {
        int stride = width * 4;
        var pixels = new byte[stride * height];

        for (int y = 0; y < height; y++)
        {
            for (int x = 0; x < width; x++)
            {
                int i = (y * stride) + (x * 4);
                pixels[i] = (byte)((x * 255 / width + tint) % 256);
                pixels[i + 1] = (byte)((y * 255 / height + tint) % 256);
                pixels[i + 2] = (byte)((x + y + tint) % 256);
                pixels[i + 3] = 255;
            }
        }

        var bitmap = BitmapSource.Create(width, height, 96, 96, PixelFormats.Bgra32, null, pixels, stride);

        var encoder = new JpegBitmapEncoder { QualityLevel = 85 };
        encoder.Frames.Add(BitmapFrame.Create(bitmap));

        using var stream = File.Create(path);
        encoder.Save(stream);
    }

    private static int CountJpegs()
        => Directory.Exists(ThumbnailCache.Root)
            ? Directory.EnumerateFiles(ThumbnailCache.Root, "*.jpg").Count()
            : 0;

    private static long Bytes()
        => Directory.Exists(ThumbnailCache.Root)
            ? Directory.EnumerateFiles(ThumbnailCache.Root, "*.jpg").Sum(p => new FileInfo(p).Length)
            : 0;

    private static void DeleteFolder(string path)
    {
        try
        {
            if (Directory.Exists(path)) Directory.Delete(path, recursive: true);
        }
        catch
        {
            // Si queda algo, no cambia el resultado de la prueba.
        }
    }
}
