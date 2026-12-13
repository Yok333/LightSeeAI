// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LightSeeAI.Imaging;

namespace LightSeeAI.Catalog;

/// <summary>Metadatos de un archivo y estado de su miniatura.</summary>
public sealed record ThumbResult(PhotoMetadata Metadata, bool Ready, bool FromCache);

/// <summary>
/// Metadatos + miniatura en la caché de disco. Primero intenta la vista previa
/// incrustada (rápida); solo si no hay, revela el RAW completo (lento).
/// No retiene las imágenes: la cuadrícula las pide cuando las necesita.
/// </summary>
public static class ThumbnailBuilder
{
    public const int ThumbWidth = 320;

    public static ThumbResult EnsureCached(string path, CancellationToken token)
    {
        var metadata = MetadataReader.Read(path);
        token.ThrowIfCancellationRequested();

        if (ThumbnailCache.Exists(path))
        {
            return new ThumbResult(metadata, true, true);
        }

        var thumb = Create(path, metadata.Orientation);
        if (thumb is null)
        {
            return new ThumbResult(metadata, false, false);
        }

        ThumbnailCache.Save(path, thumb);
        return new ThumbResult(metadata, true, false);
    }

    private static BitmapSource? Create(string path, int orientation)
    {
        if (RawLoader.IsRaw(path))
        {
            var preview = EmbeddedPreview.Extract(path);
            if (preview is { } slice)
            {
                var decoded = DecodeStream(slice.Open(), ThumbWidth);
                if (decoded is not null) return Rotate(decoded, orientation);
            }

            return DecodeRaw(path);
        }

        try
        {
            var image = new BitmapImage();
            image.BeginInit();
            image.CacheOption = BitmapCacheOption.OnLoad;
            image.CreateOptions = BitmapCreateOptions.IgnoreColorProfile;
            image.UriSource = new Uri(path, UriKind.Absolute);
            image.DecodePixelWidth = ThumbWidth;
            image.EndInit();
            image.Freeze();

            return Rotate(image, orientation);
        }
        catch
        {
            return null;
        }
    }

    /// <summary>Camino lento: revela el RAW con LibRaw y reduce. Se usa solo sin vista previa.</summary>
    private static BitmapSource? DecodeRaw(string path)
    {
        try
        {
            var full = RawLoader.Load(path, colorManaged: false).Image;
            double factor = Math.Min(1.0, (double)ThumbWidth / Math.Max(1, full.PixelWidth));
            BitmapSource scaled = factor < 0.999
                ? new TransformedBitmap(full, new ScaleTransform(factor, factor))
                : full;

            if (scaled.CanFreeze) scaled.Freeze();
            return scaled;
        }
        catch
        {
            return null;
        }
    }

    private static BitmapSource? DecodeStream(Stream stream, int width)
    {
        try
        {
            var image = new BitmapImage();
            image.BeginInit();
            image.CacheOption = BitmapCacheOption.OnLoad;
            image.CreateOptions = BitmapCreateOptions.IgnoreColorProfile;
            image.DecodePixelWidth = width;
            image.StreamSource = stream;
            image.EndInit();
            image.Freeze();

            return image.PixelWidth < 32 || image.PixelHeight < 32 ? null : image;
        }
        catch
        {
            return null;
        }
        finally
        {
            stream.Dispose();
        }
    }

    /// <summary>Aplica la orientación EXIF y devuelve píxeles ya derechos.</summary>
    private static BitmapSource Rotate(BitmapSource source, int orientation)
    {
        double angle = orientation switch
        {
            3 or 4 => 180,
            5 or 6 => 90,
            7 or 8 => 270,
            _ => 0,
        };

        if (angle == 0) return source;

        var rotated = new TransformedBitmap(source, new RotateTransform(angle));
        rotated.Freeze();
        return rotated;
    }
}
