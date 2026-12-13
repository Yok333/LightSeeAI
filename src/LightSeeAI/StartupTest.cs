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
/// Mide el arranque y el desplazamiento con una carpeta grande. El arranque se
/// cuenta desde que nace el proceso hasta que la cuadrícula tiene sus primeras
/// miniaturas. Usa un catálogo aparte para no tocar el del usuario.
/// </summary>
public static class StartupTest
{
    private const int MaxStartupMs = 3000;
    private const double MaxJumpMs = 100;
    private const double MaxWheelMs = 50;
    private const int Steps = 30;

    public static int Run(string folder, string? database, string? textPath)
    {
        var log = new StringBuilder();
        int failures = 0;
        MainWindow? window = null;

        try
        {
            var startTime = Process.GetCurrentProcess().StartTime.ToUniversalTime();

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

            if (database is not null) window.UseCatalogForTest(database);

            var main = window;
            var done = new TaskCompletionSource();
            double gridMs = 0;
            double readyMs = 0;
            int thumbs = 0;
            double memory = 0;
            string phases = "";

            window.Show();
            double shownMs = Since(startTime);

            window.Dispatcher.InvokeAsync(async () =>
            {
                try
                {
                    await main.OpenFolderAsync(folder);
                    main.UpdateLayout();
                    await main.Dispatcher.InvokeAsync(() => { }, DispatcherPriority.ApplicationIdle);
                    gridMs = Since(startTime);

                    await main.Indexing;
                    main.UpdateLayout();
                    await main.Dispatcher.InvokeAsync(() => { }, DispatcherPriority.ApplicationIdle);

                    main.UpdateLayout();
                    readyMs = Since(startTime);
                    thumbs = main.LoadedThumbCount;
                    memory = Megabytes();
                    phases = main.Timings;
                    done.SetResult();
                }
                catch (Exception ex)
                {
                    done.SetException(ex);
                }
            });

            Wait(done.Task);

            // Desplazamiento: saltos repartidos por toda la lista.
            double total = 0;
            double worst = 0;

            for (int step = 0; step < Steps; step++)
            {
                int row = (int)Math.Round((double)step / Steps * (window.RowCount - 1));

                var jump = Stopwatch.StartNew();
                window.ScrollToRow(row);
                jump.Stop();

                total += jump.Elapsed.TotalMilliseconds;
                worst = Math.Max(worst, jump.Elapsed.TotalMilliseconds);
            }

            double average = total / Steps;

            // Desplazamiento corto, como una vuelta de rueda: fila por fila.
            int startRow = Math.Min(window.RowCount - 1, Math.Max(1, window.RowCount / 2));
            window.ScrollToRow(startRow);

            double wheelTotal = 0;
            double wheelWorst = 0;
            const int wheelSteps = 20;

            for (int step = 1; step <= wheelSteps; step++)
            {
                int row = Math.Min(window.RowCount - 1, startRow + step);

                var jump = Stopwatch.StartNew();
                window.ScrollToRow(row);
                jump.Stop();

                wheelTotal += jump.Elapsed.TotalMilliseconds;
                wheelWorst = Math.Max(wheelWorst, jump.Elapsed.TotalMilliseconds);
            }

            double wheelAverage = wheelTotal / wheelSteps;

            log.AppendLine("carpeta       " + folder);
            log.AppendLine("catálogo      " + (database ?? "(el normal)"));
            log.AppendLine($"fotos         {window.PhotoCount:n0}   filas {window.RowCount:n0}   columnas {window.ColumnCount}");
            log.AppendLine(string.Format(CultureInfo.InvariantCulture, "ventana       {0:F0} ms desde el arranque", shownMs));
            log.AppendLine(string.Format(CultureInfo.InvariantCulture, "cuadrícula    {0:F0} ms desde el arranque", gridMs));
            log.AppendLine(string.Format(CultureInfo.InvariantCulture, "lista lista   {0:F0} ms desde el arranque", readyMs));
            log.AppendLine("fases         " + phases);
            log.AppendLine(string.Format(CultureInfo.InvariantCulture, "miniaturas    {0} cargadas, {1:F0} MB", thumbs, memory));
            log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "salto         media {0:F0} ms   peor {1:F0} ms ({2} saltos)", average, worst, Steps));
            log.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "rueda         media {0:F0} ms   peor {1:F0} ms ({2} filas seguidas)", wheelAverage, wheelWorst, wheelSteps));
            log.AppendLine();

            failures += Check(log, "arranque", gridMs <= MaxStartupMs,
                string.Format(CultureInfo.InvariantCulture, "{0:F0} ms (límite {1})", gridMs, MaxStartupMs));

            failures += Check(log, "salto de fila", average <= MaxJumpMs && worst <= MaxJumpMs * 3,
                string.Format(CultureInfo.InvariantCulture, "media {0:F0} ms, peor {1:F0} ms", average, worst));

            failures += Check(log, "rueda", wheelAverage <= MaxWheelMs,
                string.Format(CultureInfo.InvariantCulture, "media {0:F0} ms (límite {1})", wheelAverage, MaxWheelMs));
        }
        catch (Exception ex)
        {
            failures++;
            log.AppendLine("ERROR  " + ex);
        }
        finally
        {
            window?.Close();
        }

        log.AppendLine();
        log.AppendLine(failures == 0 ? "resultado   todo pasa" : $"resultado   {failures} fallo(s)");

        if (textPath is not null) File.WriteAllText(textPath, log.ToString());

        return failures == 0 ? 0 : 1;
    }

    private static int Check(StringBuilder log, string name, bool ok, string detail)
    {
        log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(14) + detail);
        return ok ? 0 : 1;
    }

    /// <summary>Espera una tarea sin bloquear el despachador, que es el dueño de la ventana.</summary>
    private static void Wait(Task task)
    {
        if (task.IsCompleted)
        {
            task.GetAwaiter().GetResult();
            return;
        }

        var frame = new DispatcherFrame();
        task.ContinueWith(_ => frame.Continue = false, TaskScheduler.Default);
        Dispatcher.PushFrame(frame);
        task.GetAwaiter().GetResult();
    }

    private static double Since(DateTime start)
        => (DateTime.UtcNow - start).TotalMilliseconds;

    private static double Megabytes()
        => Process.GetCurrentProcess().PrivateMemorySize64 / 1024.0 / 1024.0;
}
