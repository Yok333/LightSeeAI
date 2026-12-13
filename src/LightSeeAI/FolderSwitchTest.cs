// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using LightSeeAI.Catalog;

namespace LightSeeAI;

/// <summary>
/// Abre dos carpetas seguidas por el mismo camino que «Abrir carpeta…»
/// (<see cref="MainWindow.OpenFolderAsync"/>) y comprueba que la lista se
/// reemplaza. También prueba los dos órdenes del cambio rápido: la carpeta
/// anterior puede terminar de leerse antes o después de la nueva.
/// </summary>
public static class FolderSwitchTest
{
    private const int First = 300;
    private const int Second = 120;

    /// <summary>Carpeta grande: su lectura tarda más y llega después de la chica.</summary>
    private const int Big = 1500;

    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int Run(string? textPath)
    {
        Log.Clear();
        _failures = 0;

        string work = Path.Combine(Path.GetTempPath(), "lightseeai-foldertest");
        string database = Path.Combine(Path.GetTempPath(), "lightseeai-foldertest.db");
        MainWindow? window = null;

        try
        {
            DeleteFolder(work);
            DeleteDatabase(database);

            string first = Path.Combine(work, "primera");
            string second = Path.Combine(work, "segunda");
            string big = Path.Combine(work, "grande");

            CreateFolder(first, First, "a");
            CreateFolder(second, Second, "b");
            CreateFolder(big, Big, "c");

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

            window.UseCatalogForTest(database);
            window.Show();
            window.UpdateLayout();

            var main = window;
            var done = new TaskCompletionSource();

            window.Dispatcher.InvokeAsync(async () =>
            {
                try
                {
                    await main.OpenFolderAsync(first);
                    await main.Indexing;

                    int countFirst = main.PhotoCount;
                    int rowsFirst = main.RowCount;

                    // Marcar por la ventana escribe el .xmp al lado de la foto.
                    main.RateForTest(0, 4);
                    string marked = main.VisiblePaths[0];
                    bool wroteSidecar = File.Exists(marked + ".xmp");

                    Check("marca: escribe .xmp", wroteSidecar, marked + ".xmp");

                    await main.OpenFolderAsync(second);
                    await main.Indexing;

                    int countSecond = main.PhotoCount;
                    int rowsSecond = main.RowCount;
                    bool onlySecond = main.VisiblePaths.All(
                        path => path.StartsWith(second, StringComparison.OrdinalIgnoreCase));

                    // Cambio rápido con dos carpetas chicas: la primera lectura
                    // suele terminar antes que la segunda.
                    var early = main.OpenFolderAsync(first);
                    await main.OpenFolderAsync(second);
                    await main.Indexing;
                    await early;

                    int countEarly = main.PhotoCount;
                    bool earlyOnlySecond = main.VisiblePaths.All(
                        path => path.StartsWith(second, StringComparison.OrdinalIgnoreCase));

                    // Cambio rápido con una carpeta grande primero: se retrasa su
                    // lectura, así termina después de la chica y su resultado se descarta.
                    main.ReadFolderDelayForTest = path =>
                        path == big ? Task.Delay(300) : Task.CompletedTask;

                    var late = main.OpenFolderAsync(big);
                    await main.OpenFolderAsync(second);
                    await main.Indexing;

                    bool latePending = !late.IsCompleted;
                    await late;
                    main.ReadFolderDelayForTest = null;

                    int countLate = main.PhotoCount;
                    bool lateOnlySecond = main.VisiblePaths.All(
                        path => path.StartsWith(second, StringComparison.OrdinalIgnoreCase));

                    Check("primera carpeta", countFirst == First && rowsFirst == Rows(main, First),
                        $"{countFirst} fotos, {rowsFirst} filas");

                    Check("segunda carpeta: reemplaza", countSecond == Second,
                        $"{countSecond} fotos (no {First + Second})");

                    Check("segunda carpeta: filas", rowsSecond == Rows(main, Second),
                        $"{rowsSecond} filas");

                    Check("segunda carpeta: solo sus fotos", onlySecond,
                        onlySecond ? "todas de la segunda" : "quedaron fotos de la primera");

                    Check("cambio rápido: reemplaza", countEarly == Second,
                        $"{countEarly} fotos (no {First + Second})");

                    Check("cambio rápido: solo sus fotos", earlyOnlySecond,
                        earlyOnlySecond ? "todas de la segunda" : "quedaron fotos de la primera");

                    Check("lectura lenta: llega después", latePending,
                        latePending ? "la grande terminó después" : "la grande terminó primero");

                    Check("lectura lenta: reemplaza", countLate == Second,
                        $"{countLate} fotos (no {Big + Second})");

                    Check("lectura lenta: solo sus fotos", lateOnlySecond,
                        lateOnlySecond ? "todas de la segunda" : "quedaron fotos de la grande");

                    // Una foto borrada: sale de la lista y deja aviso.
                    string removed = main.VisiblePaths[5];
                    File.Delete(removed);

                    await main.OpenFolderAsync(second);
                    await main.Indexing;

                    Check("faltante: aviso", main.MissingCountForTest == 1 && main.MissingBarForTest,
                        $"{main.MissingCountForTest} foto, aviso {(main.MissingBarForTest ? "sí" : "no")}");

                    Check("faltante: fuera de la lista", main.PhotoCount == Second - 1,
                        $"{main.PhotoCount} fotos (no {Second})");

                    done.SetResult();
                }
                catch (Exception ex)
                {
                    done.SetException(ex);
                }
            });

            Wait(done.Task);
        }
        catch (Exception ex)
        {
            _failures++;
            Log.AppendLine("ERROR  " + ex);
        }
        finally
        {
            window?.Close();
            DeleteFolder(work);
            DeleteDatabase(database);
        }

        Log.AppendLine();
        Log.AppendLine(_failures == 0 ? "resultado   todo pasa" : $"resultado   {_failures} fallo(s)");

        if (textPath is not null) File.WriteAllText(textPath, Log.ToString());

        return _failures == 0 ? 0 : 1;
    }

    /// <summary>Filas que debería tener una lista de tantas fotos con las columnas de ahora.</summary>
    private static int Rows(MainWindow window, int photos)
        => (photos + Math.Max(1, window.ColumnCount) - 1) / Math.Max(1, window.ColumnCount);

    /// <summary>Copias de un JPEG chico; el codificador se usa una sola vez.</summary>
    private static void CreateFolder(string folder, int count, string prefix)
    {
        Directory.CreateDirectory(folder);

        string template = Path.Combine(Path.GetDirectoryName(folder)!, $"plantilla-{prefix}.jpg");
        CreateJpeg(template, 320, 200, prefix[0]);

        for (int i = 0; i < count; i++)
        {
            File.Copy(template, Path.Combine(folder, $"{prefix}_{i:D4}.jpg"));
        }

        File.Delete(template);
    }

    private static void Check(string name, bool ok, string detail)
    {
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(34) + detail);
        if (!ok) _failures++;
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

    private static void CreateJpeg(string path, int width, int height, int tint)
    {
        int stride = width * 4;
        var pixels = new byte[stride * height];

        for (int y = 0; y < height; y++)
        {
            for (int x = 0; x < width; x++)
            {
                int i = (y * stride) + (x * 4);
                pixels[i] = (byte)((x + tint) % 256);
                pixels[i + 1] = (byte)((y + tint) % 256);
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

    private static void DeleteDatabase(string path)
    {
        foreach (string suffix in new[] { "", "-wal", "-shm" })
        {
            try
            {
                if (File.Exists(path + suffix)) File.Delete(path + suffix);
            }
            catch
            {
                // Si queda el archivo, la prueba igual informa el resultado.
            }
        }
    }

    private static void DeleteFolder(string path)
    {
        try
        {
            if (Directory.Exists(path)) Directory.Delete(path, recursive: true);
        }
        catch
        {
            // Igual que arriba.
        }
    }
}
