// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace LightSeeAI.Imaging;

/// <summary>
/// Tubería del revelado: exposición y balance de blancos en luz lineal, después
/// curva y saturación. Trabaja sobre píxeles BGRA de 8 bits.
/// </summary>
public static class Develop
{
    /// <summary>Lado máximo de la vista previa. Más grande no se nota en pantalla.</summary>
    public const int PreviewSide = 1600;

    public static BitmapSource Apply(BitmapSource source, DevelopSettings settings)
    {
        int width = source.PixelWidth;
        int height = source.PixelHeight;
        int stride = width * 4;

        var pixels = new byte[stride * height];
        source.CopyPixels(pixels, stride, 0);

        ApplyInPlace(pixels, width, height, settings);

        var result = BitmapSource.Create(
            width, height, 96, 96, PixelFormats.Bgra32, null, pixels, stride);
        result.Freeze();
        return result;
    }

    /// <summary>Aplica los ajustes sobre píxeles BGRA, en el lugar.</summary>
    public static void ApplyInPlace(byte[] pixels, int width, int height, DevelopSettings settings)
    {
        if (width <= 0 || height <= 0) return;

        var table = BuildTable(settings);
        double saturation = 1 + Math.Clamp(settings.Saturation, -100, 100) / 100.0;
        bool colored = Math.Abs(saturation - 1) > 1e-9;

        // Una vista previa de 1600 px pesa más de un millón de píxeles: por filas, en paralelo.
        if ((long)width * height >= 400_000)
        {
            int stride = width * 4;
            Parallel.For(0, height, y => ApplySpan(pixels, y * stride, width, table, saturation, colored));
        }
        else
        {
            ApplySpan(pixels, 0, width * height, table, saturation, colored);
        }
    }

    private static void ApplySpan(
        byte[] pixels, int start, int count, byte[,] table, double saturation, bool colored)
    {
        int end = start + (count * 4);

        for (int i = start; i < end; i += 4)
        {
            byte b = table[2, pixels[i]];
            byte g = table[1, pixels[i + 1]];
            byte r = table[0, pixels[i + 2]];

            if (colored)
            {
                double luma = (0.2126 * r) + (0.7152 * g) + (0.0722 * b);
                r = (byte)Math.Clamp(Math.Round(luma + ((r - luma) * saturation)), 0, 255);
                g = (byte)Math.Clamp(Math.Round(luma + ((g - luma) * saturation)), 0, 255);
                b = (byte)Math.Clamp(Math.Round(luma + ((b - luma) * saturation)), 0, 255);
            }

            pixels[i] = b;
            pixels[i + 1] = g;
            pixels[i + 2] = r;
        }
    }

    /// <summary>Copia reducida para la vista previa; devuelve la misma si ya es chica.</summary>
    public static BitmapSource Downscale(BitmapSource source, int maxSide)
    {
        int side = Math.Max(source.PixelWidth, source.PixelHeight);
        if (side <= maxSide) return source;

        double scale = maxSide / (double)side;
        var reduced = new TransformedBitmap(source, new ScaleTransform(scale, scale));
        reduced.Freeze();

        var converted = new FormatConvertedBitmap(reduced, PixelFormats.Bgra32, null, 0);
        converted.Freeze();
        return converted;
    }

    /// <summary>Tabla por canal: 256 valores de entrada, 256 de salida.</summary>
    private static byte[,] BuildTable(DevelopSettings settings)
    {
        double ev = Math.Clamp(settings.Exposure, -5, 5);
        double warmth = (Math.Clamp(settings.Temperature, 2000, 12000) - 6500) / 4500.0;
        double tint = Math.Clamp(settings.Tint, -100, 100) / 100.0;
        double factor = Math.Pow(2, ev);

        double[] gains =
        {
            factor * Math.Pow(2, (0.35 * warmth) + (0.05 * tint)),
            factor * Math.Pow(2, -0.20 * tint),
            factor * Math.Pow(2, (-0.35 * warmth) + (0.05 * tint)),
        };

        var curve = CurveTable(settings.EffectiveCurve);
        var table = new byte[3, 256];

        for (int channel = 0; channel < 3; channel++)
        {
            for (int value = 0; value < 256; value++)
            {
                double linear = ToLinear(value / 255.0) * gains[channel];
                double encoded = ToSrgb(Math.Clamp(linear, 0, 1));
                int index = (int)Math.Round(encoded * 255);
                table[channel, value] = curve[Math.Clamp(index, 0, 255)];
            }
        }

        return table;
    }

    private static byte[] CurveTable(IReadOnlyList<CurvePoint> points)
    {
        var table = new byte[256];

        for (int value = 0; value < 256; value++)
        {
            table[value] = (byte)Math.Clamp(Math.Round(Map(points, value)), 0, 255);
        }

        return table;
    }

    /// <summary>Interpola en línea recta entre los puntos de la curva.</summary>
    public static double Map(IReadOnlyList<CurvePoint> points, double x)
    {
        if (points.Count == 0) return x;
        if (points.Count == 1) return points[0].Y;

        for (int i = 0; i < points.Count - 1; i++)
        {
            var from = points[i];
            var to = points[i + 1];

            if (x > to.X) continue;

            double span = to.X - from.X;
            if (span <= 0) return to.Y;

            return from.Y + ((to.Y - from.Y) * ((x - from.X) / span));
        }

        return points[^1].Y;
    }

    private static double ToLinear(double value)
        => value <= 0.04045 ? value / 12.92 : Math.Pow((value + 0.055) / 1.055, 2.4);

    private static double ToSrgb(double value)
        => value <= 0.0031308 ? value * 12.92 : (1.055 * Math.Pow(value, 1 / 2.4)) - 0.055;
}
