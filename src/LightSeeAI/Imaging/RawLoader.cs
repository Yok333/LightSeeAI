// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.IO;
using System.Windows.Media.Imaging;
using ImageMagick;
using LightSeeAI.Catalog;

namespace LightSeeAI.Imaging;

public sealed record PhotoInfo(
    string FileName,
    string Camera,
    string Lens,
    string Exposure,
    string Iso,
    string Aperture,
    string FocalLength,
    string DateTaken,
    int Width,
    int Height,
    long FileBytes);

public sealed record LoadResult(
    BitmapSource Image,
    PhotoInfo Info,
    string ColorNote,
    double DecodeMs,
    double ColorMs,
    double TotalMs);

/// <summary>
/// Abre un RAW con LibRaw (a través del delegado de ImageMagick) y lo deja como
/// imagen sRGB de 8 bits lista para pantalla, convertida al perfil del monitor.
/// </summary>
public static class RawLoader
{
    public static readonly string[] Extensions =
    {
        ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".raf", ".rw2", ".rwl",
        ".orf", ".dng", ".pef", ".srw", ".x3f", ".3fr", ".fff", ".iiq", ".mos", ".mrw",
        ".erf", ".kdc", ".dcr", ".raw", ".tif", ".tiff"
    };

    public static bool IsRaw(string path)
        => Extensions.Contains(Path.GetExtension(path).ToLowerInvariant());

    public static LoadResult Load(string path, bool colorManaged)
    {
        var total = Stopwatch.StartNew();

        var readSettings = new MagickReadSettings
        {
            // Un solo fotograma y sin aplicar perfiles de salida propios de ImageMagick.
            FrameCount = 1,
        };

        using var image = new MagickImage(path, readSettings);
        var metadata = MetadataReader.Read(path);

        // LibRaw entrega los píxeles sin rotar y descarta la etiqueta, así que la
        // orientación EXIF se aplica aquí. Sin esto, un RAW vertical sale de costado.
        if (metadata.Orientation is >= 2 and <= 8)
        {
            image.Orientation = (Orientation)metadata.Orientation;
            image.AutoOrient();
        }

        image.Orientation = Orientation.TopLeft;

        double decodeMs = total.Elapsed.TotalMilliseconds;
        var colorWatch = Stopwatch.StartNew();

        string colorNote = ApplyColorManagement(image, colorManaged);

        double colorMs = colorWatch.Elapsed.TotalMilliseconds;
        var bitmap = ToBitmapSource(image);

        var info = ReadInfo(metadata, path, bitmap.PixelWidth, bitmap.PixelHeight);
        bitmap.Freeze();

        total.Stop();
        return new LoadResult(bitmap, info, colorNote, decodeMs, colorMs, total.Elapsed.TotalMilliseconds);
    }

    private static readonly Lazy<ColorProfile?> SystemSrgbProfile = new(LoadSystemSrgb);

    /// <summary>Perfil sRGB que instala Windows. Se usa como espacio de origen del RAW.</summary>
    private static ColorProfile? LoadSystemSrgb()
    {
        try
        {
            string root = Environment.GetFolderPath(Environment.SpecialFolder.System);
            string path = Path.Combine(root, "spool", "drivers", "color", "sRGB Color Space Profile.icm");
            return File.Exists(path) ? new ColorProfile(path) : null;
        }
        catch
        {
            return null;
        }
    }

    private static string ApplyColorManagement(MagickImage image, bool colorManaged)
    {
        var embedded = image.GetColorProfile();
        string sourceName = embedded?.Description is { Length: > 0 } d ? d : "sRGB";

        if (!colorManaged)
        {
            return $"sin administración (asumido {sourceName})";
        }

        var monitor = DisplayProfile.Profile;
        if (monitor is null)
        {
            return $"{sourceName} → sRGB (Windows no informa perfil de monitor)";
        }

        var srgb = SystemSrgbProfile.Value;
        if (srgb is null)
        {
            return $"{sourceName} → sRGB (no se encontró el perfil sRGB del sistema)";
        }

        try
        {
            image.TransformColorSpace(monitor, embedded ?? srgb);
            return $"{sourceName} → {DisplayProfile.Name}";
        }
        catch
        {
            return $"{sourceName} → sRGB (falló la conversión al perfil del monitor)";
        }
    }

    private static BitmapSource ToBitmapSource(MagickImage image)
    {
        int width = (int)image.Width;
        int height = (int)image.Height;

        image.Depth = 8;
        image.ColorSpace = ColorSpace.sRGB;

        byte[] pixels = image.ToByteArray(MagickFormat.Bgra);
        int expected = width * height * 4;

        if (pixels.Length < expected)
        {
            throw new InvalidOperationException(
                $"Datos de píxel incompletos: {pixels.Length} bytes, se esperaban {expected}.");
        }

        if (pixels.Length > expected)
        {
            Array.Resize(ref pixels, expected);
        }

        var bitmap = BitmapSource.Create(
            width, height, 96, 96, System.Windows.Media.PixelFormats.Bgra32, null, pixels, width * 4);
        bitmap.Freeze();
        return bitmap;
    }

    private static PhotoInfo ReadInfo(PhotoMetadata metadata, string path, int width, int height)
        => new(Path.GetFileName(path),
            metadata.Camera,
            metadata.Lens,
            metadata.Exposure,
            metadata.Iso,
            metadata.Aperture,
            metadata.Focal,
            metadata.Taken,
            width,
            height,
            new FileInfo(path).Length);
}
