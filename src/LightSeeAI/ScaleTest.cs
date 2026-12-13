// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Threading;

namespace LightSeeAI;

/// <summary>
/// Prueba de escala sin pantalla: abre una carpeta de 50 000 fotos y comprueba
/// que la ventana solo tiene fichas de las filas visibles, y que el recorrido
/// no crece en memoria.
/// </summary>
public static class ScaleTest
{
    private const int MaxItems = 60;

    public static int Run(int count, string? textPath)
    {
        var log = new StringBuilder();
        int failures = 0;

        string folder = Path.Combine(Path.GetTempPath(), "lightseeai-scale-" + count);
        MainWindow? window = null;

        try
        {
            Directory.CreateDirectory(folder);
            CreateFiles(folder, count);

            window = new MainWindow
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
            Collect();

            double baseline = Megabytes();

            var watch = Stopwatch.StartNew();
            window.LoadFolderForTest(folder, loadThumbs: false);
            watch.Stop();
            Collect();

            double loaded = Megabytes();
            int itemsAtTop = window.LiveItemCount;

            var scrollWatch = new Stopwatch();
            double peakMemory = loaded;
            int peakItems = itemsAtTop;

            for (int step = 0; step < 20; step++)
            {
                int row = (int)((double)step / 20 * (window.RowCount - 1));

                scrollWatch.Restart();
                window.ScrollToRow(row);
                scrollWatch.Stop();

                peakItems = Math.Max(peakItems, window.LiveItemCount);
                Collect();
                peakMemory = Math.Max(peakMemory, Megabytes());
            }

            log.AppendLine("carpeta     " + folder);
            log.AppendLine($"fotos       {window.PhotoCount:n0}   filas {window.RowCount:n0}   columnas {window.ColumnCount}");
            log.AppendLine(string.Format(CultureInfo.InvariantCulture, "abrir       {0:F1} s (incluye indexar)", watch.Elapsed.TotalSeconds));
            log.AppendLine(string.Format(CultureInfo.InvariantCulture, "salto       {0:F0} ms por fila (media de 20)", scrollWatch.Elapsed.TotalMilliseconds));
            log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "memoria     vacía {0:F0} MB   abierta {1:F0} MB   pico al recorrer {2:F0} MB",
                baseline, loaded, peakMemory));
            log.AppendLine($"fichas      al inicio {itemsAtTop}   pico {peakItems}   (límite {MaxItems})");
            log.AppendLine();

            if (window.PhotoCount != count)
            {
                failures++;
                log.AppendLine($"FALLA lista: se esperaban {count:n0} fotos y hay {window.PhotoCount:n0}");
            }
            else
            {
                log.AppendLine($"PASA  lista: {window.PhotoCount:n0} fotos");
            }

            if (itemsAtTop > MaxItems || peakItems > MaxItems)
            {
                failures++;
                log.AppendLine($"FALLA fichas: pico {peakItems} sobre el límite {MaxItems}");
            }
            else
            {
                log.AppendLine($"PASA  fichas: pico {peakItems} de {MaxItems}");
            }

            double growth = peakMemory - loaded;
            if (growth > 150)
            {
                failures++;
                log.AppendLine(string.Format(CultureInfo.InvariantCulture, "FALLA memoria: sube {0:F0} MB al recorrer", growth));
            }
            else
            {
                log.AppendLine(string.Format(CultureInfo.InvariantCulture, "PASA  memoria: sube {0:F0} MB al recorrer 50 000 fotos", growth));
            }
        }
        catch (Exception ex)
        {
            failures++;
            log.AppendLine("ERROR  " + ex);
        }
        finally
        {
            window?.Close();

            try
            {
                Directory.Delete(folder, recursive: true);
            }
            catch
            {
                // Si algún archivo queda tomado, el próximo arranque lo borra.
            }
        }

        log.AppendLine();
        log.AppendLine(failures == 0 ? "resultado   todo pasa" : $"resultado   {failures} fallo(s)");

        if (textPath is not null) File.WriteAllText(textPath, log.ToString());

        return failures == 0 ? 0 : 1;
    }

    private static void CreateFiles(string folder, int count)
    {
        int existing = Directory.GetFiles(folder).Length;
        if (existing >= count) return;

        // Archivos vacíos: alcanzan para medir la lista, las filas y la memoria.
        for (int i = 0; i < count; i++)
        {
            string path = Path.Combine(folder, $"foto_{i:D5}.jpg");
            if (File.Exists(path)) continue;

            using var stream = File.Create(path);
        }
    }

    private static void Collect()
    {
        GC.Collect();
        GC.WaitForPendingFinalizers();
        GC.Collect();
    }

    private static double Megabytes()
        => Process.GetCurrentProcess().PrivateMemorySize64 / 1024.0 / 1024.0;
}
