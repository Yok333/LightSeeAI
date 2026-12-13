// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace LightSeeAI;

/// <summary>
/// Mide la memoria de la vista de contactos sin abrir pantalla: indexa una carpeta,
/// recorre sus filas y comprueba que solo viven las miniaturas visibles.
/// </summary>
public static class GalleryTest
{
    private const int MaxLoaded = 60;

    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int Run(string folder, string? textPath, string? pngPath)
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
            window.UpdateLayout();
            Pump(window);
            Collect();

            double baseline = Megabytes();

            var watch = Stopwatch.StartNew();
            window.LoadFolderForTest(folder, loadThumbs: false);
            watch.Stop();
            Collect();

            double afterIndex = Megabytes();
            int loadedAtTop = window.LoadedThumbCount;

            var scrollWatch = new Stopwatch();
            int peakLoaded = loadedAtTop;
            double peakMemory = afterIndex;
            double scrollTime = 0;
            int steps = Math.Max(1, Math.Min(30, window.RowCount));

            for (int step = 0; step < steps; step++)
            {
                int row = (int)Math.Round((double)step / steps * (window.RowCount - 1));

                scrollWatch.Restart();
                window.ScrollToRow(row);
                scrollWatch.Stop();
                scrollTime += scrollWatch.Elapsed.TotalMilliseconds;

                peakLoaded = Math.Max(peakLoaded, window.LoadedThumbCount);

                Collect();
                peakMemory = Math.Max(peakMemory, Megabytes());
            }

            // Comparación: lo que costaría tener todas las miniaturas a la vez.
            Collect();
            double beforeEager = Megabytes();
            window.LoadAllThumbs();
            Collect();
            double withAll = Megabytes();
            int allLoaded = window.LoadedThumbCount;

            window.ReleaseAllThumbs();
            Collect();
            double afterRelease = Megabytes();

            Log.AppendLine("folder      " + folder);
            Log.AppendLine($"fotos       {window.PhotoCount:n0}   filas {window.RowCount:n0}   columnas {window.ColumnCount}");
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "indexado    {0:F1} s", watch.Elapsed.TotalSeconds));
            Log.AppendLine();
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture, "memoria     ventana vacía {0:F0} MB", baseline));
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture, "            tras indexar   {0:F0} MB", afterIndex));
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture, "            pico al hojear {0:F0} MB", peakMemory));
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture, "            todas a la vez {0:F0} MB", withAll));
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture, "            tras soltarlas {0:F0} MB", afterRelease));
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "miniaturas  visibles al inicio {0}   pico {1}   todas {2}", loadedAtTop, peakLoaded, allLoaded));
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "desplazar   {0:F0} ms por salto (media de {1})", scrollTime / steps, steps));
            Log.AppendLine();

            Check("carga: solo lo visible", loadedAtTop > 0 && loadedAtTop <= MaxLoaded,
                $"al inicio hay {loadedAtTop} miniaturas cargadas");

            Check("carga: no crece al recorrer", peakLoaded <= MaxLoaded,
                $"pico {peakLoaded} (límite {MaxLoaded})");

            Check("memoria: no crece al recorrer", peakMemory - afterIndex <= 80,
                string.Format(CultureInfo.InvariantCulture,
                    "sube {0:F0} MB sobre la carpeta indexada", peakMemory - afterIndex));

            // Con una carpeta chica no hay nada que cargar de más: no se puede medir.
            double eager = withAll - beforeEager;
            Check("memoria: se libera al soltar", eager < 20 || withAll - afterRelease >= eager * 0.5,
                eager < 20
                    ? "no aplica: la carpeta es chica, no hubo que cargar de más"
                    : string.Format(CultureInfo.InvariantCulture,
                        "todas {0:F0} MB, después {1:F0} MB", withAll, afterRelease));

            double perThumb = allLoaded == 0 ? 0 : (withAll - beforeEager) * 1024 * 1024 / allLoaded;
            Log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "por miniatura {0:F0} KB   (3000: {1:F1} GB si estuvieran todas; 50000: {2:F0} GB)",
                perThumb / 1024, perThumb * 3000 / 1024.0 / 1024 / 1024, perThumb * 50000 / 1024.0 / 1024 / 1024));

            if (pngPath is not null)
            {
                window.ScrollToRow(0);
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
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(32) + detail);
        if (!ok) _failures++;
    }

    private static void Pump(Window window)
        => window.Dispatcher.Invoke(() => { }, DispatcherPriority.ApplicationIdle);

    private static void Collect()
    {
        GC.Collect();
        GC.WaitForPendingFinalizers();
        GC.Collect();
    }

    private static double Megabytes()
        => Process.GetCurrentProcess().PrivateMemorySize64 / 1024.0 / 1024.0;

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
