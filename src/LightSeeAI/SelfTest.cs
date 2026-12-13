// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Globalization;
using System.IO;
using System.Text;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LightSeeAI.Imaging;

namespace LightSeeAI;

/// <summary>
/// Decodifica un RAW sin abrir ventana, mide la imagen resultante y la guarda en PNG.
/// Sirve para comprobar el color de forma reproducible.
/// </summary>
public static class SelfTest
{
    public static int Run(string input, string? pngPath, string? textPath)
    {
        try
        {
            var result = RawLoader.Load(input, colorManaged: true);
            var bitmap = result.Image;

            int width = bitmap.PixelWidth;
            int height = bitmap.PixelHeight;
            int stride = width * 4;
            var pixels = new byte[stride * height];
            bitmap.CopyPixels(pixels, stride, 0);

            double sumR = 0, sumG = 0, sumB = 0;
            int minR = 255, minG = 255, minB = 255;
            int maxR = 0, maxG = 0, maxB = 0;
            long black = 0, white = 0;

            for (int i = 0; i < pixels.Length; i += 4)
            {
                byte b = pixels[i], g = pixels[i + 1], r = pixels[i + 2];
                sumR += r; sumG += g; sumB += b;
                if (r < minR) minR = r;
                if (g < minG) minG = g;
                if (b < minB) minB = b;
                if (r > maxR) maxR = r;
                if (g > maxG) maxG = g;
                if (b > maxB) maxB = b;
                if (r <= 1 && g <= 1 && b <= 1) black++;
                if (r >= 254 && g >= 254 && b >= 254) white++;
            }

            double count = (double)width * height;

            var sb = new StringBuilder();
            sb.AppendLine("file        " + Path.GetFileName(input));
            sb.AppendLine("size        " + width + "x" + height);
            sb.AppendLine("camera      " + result.Info.Camera);
            sb.AppendLine("lens        " + result.Info.Lens);
            sb.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "exposure    {0}  {1}  ISO {2}  {3}  {4}",
                result.Info.Exposure, result.Info.Aperture, result.Info.Iso,
                result.Info.FocalLength, result.Info.DateTaken));
            sb.AppendLine("color       " + result.ColorNote + "  [monitor: " + DisplayProfile.Name + "]");
            sb.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "mean rgb    {0:F2} {1:F2} {2:F2}", sumR / count, sumG / count, sumB / count));
            sb.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "range r     {0}..{1}   g {2}..{3}   b {4}..{5}", minR, maxR, minG, maxG, minB, maxB));
            sb.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "clipped     black {0:F3}%  white {1:F3}%", 100.0 * black / count, 100.0 * white / count));
            sb.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "timing      decode {0:F0} ms  color {1:F0} ms  total {2:F0} ms",
                result.DecodeMs, result.ColorMs, result.TotalMs));

            if (pngPath is not null)
            {
                var encoder = new PngBitmapEncoder();
                encoder.Frames.Add(BitmapFrame.Create(bitmap));
                using var stream = File.Create(pngPath);
                encoder.Save(stream);
                sb.AppendLine("png         " + pngPath);
            }

            if (textPath is not null)
            {
                File.WriteAllText(textPath, sb.ToString());
            }

            return 0;
        }
        catch (Exception ex)
        {
            string message = "selftest error: " + ex;
            if (textPath is not null)
            {
                File.WriteAllText(textPath, message);
            }

            return 1;
        }
    }
}
