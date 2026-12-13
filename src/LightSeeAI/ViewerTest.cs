// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Globalization;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using LightSeeAI.Catalog;
using LightSeeAI.Imaging;

namespace LightSeeAI;

/// <summary>
/// Prueba el visor sin pantalla: ajuste, zoom anclado al cursor, arrastre, límites,
/// tamaño real, correspondencia píxel a píxel y orientación de un RAW vertical.
/// </summary>
public static class ViewerTest
{
    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int Run(string rawPath, string? textPath, string? pngPath, string? referencePath)
    {
        Log.Clear();
        _failures = 0;

        try
        {
            var window = new MainWindow
            {
                Width = 1240,
                Height = 820,
                WindowStartupLocation = WindowStartupLocation.Manual,
                Left = -4000,
                Top = -300,
                ShowInTaskbar = false,
                ShowActivated = false,
            };

            window.Show();
            window.LoadForTest(rawPath);
            window.UpdateLayout();

            var viewer = window.ViewerControl;
            var source = viewer.Source ?? throw new InvalidOperationException("el visor no tiene imagen");

            var metadata = MetadataReader.Read(rawPath);
            double vw = viewer.ActualWidth;
            double vh = viewer.ActualHeight;
            double dpiScale = VisualTreeHelper.GetDpi(viewer).DpiScaleX;
            double imgW = source.PixelWidth;
            double imgH = source.PixelHeight;

            Log.AppendLine("file        " + Path.GetFileName(rawPath));
            Log.AppendLine($"ventana     {vw:F0}×{vh:F0}   dpi {dpiScale:F2}");
            Log.AppendLine($"imagen      {source.PixelWidth}×{source.PixelHeight}   orientación EXIF {metadata.Orientation}");
            Log.AppendLine($"cámara      {metadata.Camera}   {metadata.Settings}");
            Log.AppendLine();

            // 1. Barra de estado: cámara, objetivo, velocidad e ISO leídos del RAW.
            string status = window.StatusLine;
            Log.AppendLine("estado      " + status);

            Check("barra: cámara", metadata.Camera != "—" && status.Contains(metadata.Camera),
                metadata.Camera);
            Check("barra: objetivo", metadata.Lens != "—" && status.Contains(metadata.Lens),
                metadata.Lens);
            Check("barra: velocidad", metadata.Exposure != "—" && status.Contains(metadata.Exposure),
                metadata.Exposure);
            Check("barra: ISO", metadata.Iso != "—" && status.Contains("ISO " + metadata.Iso),
                "ISO " + metadata.Iso);

            // 2. Orientación: una foto vertical tiene más alto que ancho.
            bool expectsVertical = metadata.Orientation is >= 5 and <= 8;
            Check("orientación", expectsVertical ? imgH > imgW : imgW >= imgH,
                $"EXIF {metadata.Orientation}, imagen {imgW:F0}×{imgH:F0}");

            // 2. Ajuste a la ventana.
            double fitScale = Math.Min(vw / imgW, vh / imgH) * 0.98;
            Near("ajuste: escala", fitScale, viewer.Scale, 1e-3);
            Check("ajuste: entra completa",
                imgW * viewer.Scale <= vw + 0.01 && imgH * viewer.Scale <= vh + 0.01,
                $"{imgW * viewer.Scale:F1}×{imgH * viewer.Scale:F1} en {vw:F0}×{vh:F0}");
            Near("ajuste: centrada X", (vw - imgW * viewer.Scale) / 2, viewer.OffsetX, 0.51);
            Near("ajuste: centrada Y", (vh - imgH * viewer.Scale) / 2, viewer.OffsetY, 0.51);

            // 3. Zoom anclado al cursor: el punto de la imagen bajo el cursor no se mueve.
            var anchor = new Point(vw * 0.32, vh * 0.44);
            viewer.ZoomBy(4.0, new Point(vw / 2, vh / 2));
            double scaleBefore = viewer.Scale;
            var pointBefore = viewer.ToImagePoint(anchor);
            viewer.ZoomBy(1.7, anchor);
            var pointAfter = viewer.ToImagePoint(anchor);

            Near("zoom: factor", scaleBefore * 1.7, viewer.Scale, 0.02);
            Near("zoom: ancla X", pointBefore.X, pointAfter.X, 0.6);
            Near("zoom: ancla Y", pointBefore.Y, pointAfter.Y, 0.6);

            // 4. Arrastre: el desplazamiento es exacto y la imagen bajo el puntero se mueve igual.
            var probe = new Point(vw * 0.5, vh * 0.5);
            var imageAtProbe = viewer.ToImagePoint(probe);
            double offsetX = viewer.OffsetX;
            double offsetY = viewer.OffsetY;
            double scale = viewer.Scale;

            viewer.PanBy(137, 91);

            Near("arrastre: offset X", offsetX + 137, viewer.OffsetX, 0.01);
            Near("arrastre: offset Y", offsetY + 91, viewer.OffsetY, 0.01);
            Near("arrastre: imagen bajo el puntero X", imageAtProbe.X - 137 / scale,
                viewer.ToImagePoint(probe).X, 0.01);
            Near("arrastre: imagen bajo el puntero Y", imageAtProbe.Y - 91 / scale,
                viewer.ToImagePoint(probe).Y, 0.01);

            // 5. Límites: la foto no deja huecos en los bordes.
            viewer.PanBy(100000, 100000);
            double drawnW = imgW * viewer.Scale;
            double drawnH = imgH * viewer.Scale;
            Check("límite: borde superior izquierdo",
                viewer.OffsetX >= vw - drawnW - 0.01 && viewer.OffsetX <= 0.01 &&
                viewer.OffsetY >= vh - drawnH - 0.01 && viewer.OffsetY <= 0.01,
                $"offset {viewer.OffsetX:F1},{viewer.OffsetY:F1} dibujo {drawnW:F1}×{drawnH:F1}");

            // 5b. En el borde, arrastrar hacia afuera no hace nada.
            viewer.PanBy(0, 50);
            Check("límite: no pasa del borde", viewer.OffsetY <= 0.01,
                $"offset Y {viewer.OffsetY:F2} (debe quedar en 0)");

            // 6. Tamaño real: un píxel de imagen por píxel físico de pantalla.
            viewer.ActualSize();
            Near("100%: escala", 1.0 / dpiScale, viewer.Scale, 1e-6);
            Check("100%: escala en rango", !viewer.IsFitMode, "modo ajuste desactivado");

            // 7. Interior de la foto: lejos de los bordes, para que el arrastre sea libre.
            viewer.PanBy(-400, -500);

            // Un píxel de la imagen aparece en el lugar que dice el visor.
            var first = Capture(viewer, window);
            int centerX = (int)Math.Round(vw / 2);
            int centerY = (int)Math.Round(vh / 2);
            var centerImage = viewer.ToImagePoint(new Point(centerX, centerY));
            int ix = (int)Math.Round(centerImage.X);
            int iy = (int)Math.Round(centerImage.Y);

            var sourceBlock = AverageBlock(source, ix, iy, 2);
            var renderBlock = AverageBlock(first, centerX, centerY, 2);
            Check("píxel: centro coincide", ColorDistance(sourceBlock, renderBlock) <= 10,
                $"imagen ({ix},{iy}) {Describe(sourceBlock)} vs pantalla {Describe(renderBlock)}");

            // 8. Tras arrastrar, el contenido se mueve exactamente lo que se arrastró.
            //    Primero un control: dos tomas sin cambios deben ser idénticas.
            var control = Capture(viewer, window);
            var (controlX, controlY, controlError) = BestShift(first, control, centerX, centerY, 0, 0, 6, 1);
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "      control sin cambios: ({0}, {1}) error {2:F1}", controlX, controlY, controlError));

            viewer.PanBy(-137, 91);
            var second = Capture(viewer, window);

            //    En una zona lisa el emparejamiento no distingue 2 px, así que se usa
            //    el punto de mayor contraste visible.
            var detail = FindDetailedPoint(first);
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "      punto con detalle: ({0}, {1}) contraste {2:F0}", detail.X, detail.Y, detail.Variance));

            var (shiftX, shiftY, shiftError) =
                BestShift(first, second, detail.X, detail.Y, -137, 91, 8, 2);

            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "      desplazamiento: mejor ({0}, {1}) error {2:F1}", shiftX, shiftY, shiftError));

            Check("arrastre: el contenido se mueve igual",
                shiftX == -137 && shiftY == 91 && shiftError <= 1.0,
                string.Format(CultureInfo.InvariantCulture,
                    "esperado (-137, 91)  encontrado ({0}, {1})  error {2:F1}", shiftX, shiftY, shiftError));

            // 9. La miniatura del catálogo también queda derecha.
            try { File.Delete(ThumbnailCache.PathFor(rawPath)); } catch { /* puede no existir */ }
            ThumbnailBuilder.EnsureCached(rawPath, CancellationToken.None);
            ThumbnailCache.TryLoad(rawPath, out var thumb);
            Check("miniatura: orientación", thumb is not null &&
                (expectsVertical ? thumb.PixelHeight > thumb.PixelWidth : thumb.PixelWidth >= thumb.PixelHeight),
                thumb is null ? "sin miniatura" : $"{thumb.PixelWidth}×{thumb.PixelHeight}");

            // 10. El giro coincide con rotar 90° la misma foto sin orientación.
            if (referencePath is not null && expectsVertical)
            {
                var reference = RawLoader.Load(referencePath, colorManaged: false).Image;
                var rotated = new TransformedBitmap(reference, new RotateTransform(90));
                rotated.Freeze();

                Check("giro: medidas", source.PixelWidth == rotated.PixelWidth &&
                    source.PixelHeight == rotated.PixelHeight,
                    $"{source.PixelWidth}×{source.PixelHeight} vs {rotated.PixelWidth}×{rotated.PixelHeight}");

                double difference = MeanDifference(source, rotated);
                Check("giro: píxeles iguales", difference <= 1.0,
                    string.Format(CultureInfo.InvariantCulture, "diferencia media {0:F3} de 255", difference));
            }
            else if (referencePath is not null)
            {
                Log.AppendLine("--    giro: no aplica         la foto de prueba no es vertical");
            }

            if (pngPath is not null)
            {
                viewer.FitToView();
                window.UpdateLayout();
                SaveWindow(window, pngPath);
                Log.AppendLine("png         " + pngPath);
            }

            window.Close();
        }
        catch (Exception ex)
        {
            Log.AppendLine("ERROR  " + ex);
            _failures++;
        }

        Log.AppendLine();
        Log.AppendLine(_failures == 0 ? "resultado   todo pasa" : $"resultado   {_failures} fallo(s)");

        if (textPath is not null)
        {
            File.WriteAllText(textPath, Log.ToString());
        }

        return _failures == 0 ? 0 : 1;
    }

    private static void Check(string name, bool ok, string detail)
    {
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(34) + detail);
        if (!ok) _failures++;
    }

    private static void Near(string name, double expected, double actual, double tolerance)
        => Check(name, Math.Abs(expected - actual) <= tolerance,
            string.Format(CultureInfo.InvariantCulture, "esperado {0:F3}  obtenido {1:F3}  ±{2}", expected, actual, tolerance));

    private sealed record Frame(byte[] Pixels, int Stride, int Width, int Height);

    private static Frame Capture(FrameworkElement element, Window window)
    {
        // Deja correr el ciclo de dibujo antes de copiar los píxeles.
        window.Dispatcher.Invoke(() => { }, DispatcherPriority.ApplicationIdle);

        int width = (int)Math.Round(element.ActualWidth);
        int height = (int)Math.Round(element.ActualHeight);

        var target = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
        target.Render(element);

        int stride = width * 4;
        var pixels = new byte[stride * height];
        target.CopyPixels(pixels, stride, 0);

        return new Frame(pixels, stride, width, height);
    }

    private static byte[] ToPixels(BitmapSource source)
    {
        int stride = source.PixelWidth * 4;
        var pixels = new byte[stride * source.PixelHeight];
        source.CopyPixels(pixels, stride, 0);
        return pixels;
    }

    /// <summary>Media de color de un cuadrado. Suaviza el redondeo de píxeles al dibujar.</summary>
    private static (double B, double G, double R) AverageBlock(BitmapSource source, int x, int y, int radius)
        => AverageBlock(ToPixels(source), source.PixelWidth, source.PixelHeight, x, y, radius);

    private static (double B, double G, double R) AverageBlock(Frame frame, int x, int y, int radius)
        => AverageBlock(frame.Pixels, frame.Width, frame.Height, x, y, radius);

    private static (double B, double G, double R) AverageBlock(
        byte[] pixels, int width, int height, int x, int y, int radius)
    {
        double b = 0, g = 0, r = 0;
        int count = 0;

        for (int py = y - radius; py <= y + radius; py++)
        {
            if (py < 0 || py >= height) continue;

            for (int px = x - radius; px <= x + radius; px++)
            {
                if (px < 0 || px >= width) continue;

                int i = (py * width + px) * 4;
                b += pixels[i];
                g += pixels[i + 1];
                r += pixels[i + 2];
                count++;
            }
        }

        return count == 0 ? (0, 0, 0) : (b / count, g / count, r / count);
    }

    /// <summary>Diferencia media de un cuadrado, entre la primera toma y la segunda desplazada.</summary>
    private static double MatchError(Frame first, Frame second, int x, int y, int dx, int dy, int radius)
    {
        double sum = 0;
        int count = 0;

        for (int py = y - radius; py <= y + radius; py++)
        {
            for (int px = x - radius; px <= x + radius; px++)
            {
                if (px < 0 || px >= first.Width || py < 0 || py >= first.Height) continue;
                if (px + dx < 0 || px + dx >= second.Width) continue;
                if (py + dy < 0 || py + dy >= second.Height) continue;

                int i = (py * first.Width + px) * 4;
                int j = ((py + dy) * second.Width + px + dx) * 4;

                sum += Math.Abs(first.Pixels[i] - second.Pixels[j])
                     + Math.Abs(first.Pixels[i + 1] - second.Pixels[j + 1])
                     + Math.Abs(first.Pixels[i + 2] - second.Pixels[j + 2]);
                count += 3;
            }
        }

        return count < 60 ? double.NaN : sum / count;
    }

    /// <summary>
    /// Busca el desplazamiento (dx, dy) que mejor empareja un cuadrado de la primera
    /// toma con la segunda. Comprueba que el arrastre mueve la foto exactamente eso.
    /// </summary>
    private static (int Dx, int Dy, double Distance) BestShift(
        Frame first, Frame second, int x, int y, int expectedX, int expectedY, int radius, int range)
    {
        int bestX = expectedX, bestY = expectedY;
        double best = double.MaxValue;

        for (int dy = expectedY - range; dy <= expectedY + range; dy++)
        {
            for (int dx = expectedX - range; dx <= expectedX + range; dx++)
            {
                double mean = MatchError(first, second, x, y, dx, dy, radius);
                if (double.IsNaN(mean)) continue;

                if (mean < best)
                {
                    best = mean;
                    bestX = dx;
                    bestY = dy;
                }
            }
        }

        return (bestX, bestY, best);
    }

    /// <summary>Punto con más contraste local, para que el emparejamiento de píxeles sea exacto.</summary>
    private static (int X, int Y, double Variance) FindDetailedPoint(Frame frame)
    {
        int margin = 16;
        int bestX = frame.Width / 2;
        int bestY = frame.Height / 2;
        double best = -1;

        for (int y = margin; y < frame.Height - margin; y += 12)
        {
            for (int x = margin; x < frame.Width - margin; x += 12)
            {
                double sum = 0, sumSquares = 0;
                int count = 0;

                for (int py = y - 8; py <= y + 8; py++)
                {
                    for (int px = x - 8; px <= x + 8; px++)
                    {
                        int i = (py * frame.Width + px) * 4;
                        double luma = 0.114 * frame.Pixels[i] + 0.587 * frame.Pixels[i + 1] + 0.299 * frame.Pixels[i + 2];
                        sum += luma;
                        sumSquares += luma * luma;
                        count++;
                    }
                }

                double variance = sumSquares / count - (sum / count) * (sum / count);
                if (variance > best)
                {
                    best = variance;
                    bestX = x;
                    bestY = y;
                }
            }
        }

        return (bestX, bestY, best);
    }

    private static double ColorDistance((double B, double G, double R) a, (double B, double G, double R) b)
        => Math.Max(Math.Abs(a.B - b.B), Math.Max(Math.Abs(a.G - b.G), Math.Abs(a.R - b.R)));

    private static string Describe((double B, double G, double R) color)
        => string.Format(CultureInfo.InvariantCulture, "rgb({0:F0},{1:F0},{2:F0})", color.R, color.G, color.B);

    /// <summary>Diferencia media de color, muestreando de a 16 píxeles.</summary>
    private static double MeanDifference(BitmapSource a, BitmapSource b)
    {
        if (a.PixelWidth != b.PixelWidth || a.PixelHeight != b.PixelHeight) return double.MaxValue;

        var pa = ToPixels(a);
        var pb = ToPixels(b);
        int width = a.PixelWidth;
        int height = a.PixelHeight;

        double sum = 0;
        long count = 0;

        for (int y = 0; y < height; y += 16)
        {
            for (int x = 0; x < width; x += 16)
            {
                int i = (y * width + x) * 4;
                sum += Math.Abs(pa[i] - pb[i]) + Math.Abs(pa[i + 1] - pb[i + 1]) + Math.Abs(pa[i + 2] - pb[i + 2]);
                count += 3;
            }
        }

        return count == 0 ? double.MaxValue : sum / count;
    }

    private static void SaveWindow(Window window, string pngPath)
    {
        int width = (int)Math.Round(window.ActualWidth);
        int height = (int)Math.Round(window.ActualHeight);

        var target = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
        target.Render(window);

        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(target));
        using var stream = File.Create(pngPath);
        encoder.Save(stream);
    }
}
