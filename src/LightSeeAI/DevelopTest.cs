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
/// Prueba del revelado: la tubería de píxeles, el archivo .xmp, la exportación
/// y la vista previa en la ventana.
/// </summary>
public static class DevelopTest
{
    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int Run(string? textPath)
    {
        Log.Clear();
        _failures = 0;

        string work = Path.Combine(Path.GetTempPath(), "lightseeai-developtest");
        string database = Path.Combine(Path.GetTempPath(), "lightseeai-developtest.db");
        Directory.CreateDirectory(work);

        try
        {
            string jpeg = Path.Combine(work, "prueba.jpg");
            CreateJpeg(jpeg, 320, 200, 40);

            TestXmp(jpeg);
            TestPipeline();
            TestExport(jpeg, work);
            TestExportKeepsBoth(jpeg, work);
            TestWindow(jpeg, database);
        }
        catch (Exception ex)
        {
            _failures++;
            Log.AppendLine("ERROR  " + ex);
        }
        finally
        {
            DeleteFolder(work);
            DeleteDatabase(database);
        }

        Log.AppendLine();
        Log.AppendLine(_failures == 0 ? "resultado   todo pasa" : $"resultado   {_failures} fallo(s)");

        if (textPath is not null) File.WriteAllText(textPath, Log.ToString());

        return _failures == 0 ? 0 : 1;
    }

    /// <summary>Los ajustes se guardan sin borrar las marcas, y al revés.</summary>
    private static void TestXmp(string jpeg)
    {
        var develop = new DevelopSettings
        {
            Exposure = -0.75,
            Temperature = 7200,
            Tint = 12,
            Saturation = 30,
            Curve = new[] { new CurvePoint(0, 12), new CurvePoint(120, 130), new CurvePoint(255, 250) },
        };

        XmpSidecar.Write(jpeg, new XmpMarks(4, "red", new[] { "playa" }), develop);

        var saved = XmpSidecar.ReadDevelop(jpeg);
        Check("xmp: ajustes vuelven",
            saved is not null &&
            Math.Abs(saved.Exposure + 0.75) < 0.001 &&
            Math.Abs(saved.Temperature - 7200) < 0.5 &&
            Math.Abs(saved.Tint - 12) < 0.5 &&
            Math.Abs(saved.Saturation - 30) < 0.5 &&
            saved.EffectiveCurve.Count == 3,
            saved is null ? "sin ajustes" : $"{saved.EffectiveCurve.Count} puntos");

        // Marcar no borra los ajustes.
        XmpSidecar.Write(jpeg, new XmpMarks(5, "blue", new[] { "mar" }));

        var marks = XmpSidecar.Read(jpeg);
        var kept = XmpSidecar.ReadDevelop(jpeg);

        Check("xmp: marcar conserva ajustes",
            marks is { Rating: 5, Color: "blue" } && kept is not null && Math.Abs(kept.Exposure + 0.75) < 0.001,
            marks is null ? "sin marcas" : $"estrellas {marks.Rating}, {(kept is null ? "sin ajustes" : "ajustes")}");

        // Y al revés: guardar ajustes no borra las marcas.
        XmpSidecar.Write(jpeg, develop: new DevelopSettings { Exposure = 0.5 });

        var marks2 = XmpSidecar.Read(jpeg);
        var kept2 = XmpSidecar.ReadDevelop(jpeg);

        Check("xmp: ajustar conserva marcas",
            marks2 is { Rating: 5, Color: "blue" } && kept2 is not null && Math.Abs(kept2.Exposure - 0.5) < 0.001,
            marks2 is null ? "sin marcas" : $"estrellas {marks2.Rating}");

        XmpSidecar.Write(jpeg, new XmpMarks(0, "", Array.Empty<string>()), DevelopSettings.Default);
    }

    /// <summary>Exposición, saturación y curva sobre píxeles conocidos.</summary>
    private static void TestPipeline()
    {
        var grey = Solid(128, 128, 128, 4);
        var same = (byte[])grey.Clone();
        Develop.ApplyInPlace(same, 4, 1, DevelopSettings.Default);
        Check("tubería: sin ajustes no cambia", same.AsSpan().SequenceEqual(grey), "iguales");

        var brighter = (byte[])grey.Clone();
        Develop.ApplyInPlace(brighter, 4, 1, new DevelopSettings { Exposure = 1 });
        Check("tubería: +1 EV aclara", brighter[0] > grey[0] + 20, $"{grey[0]} → {brighter[0]}");

        var darker = (byte[])grey.Clone();
        Develop.ApplyInPlace(darker, 4, 1, new DevelopSettings { Exposure = -1 });
        Check("tubería: −1 EV oscurece", darker[0] < grey[0] - 10, $"{grey[0]} → {darker[0]}");

        var color = Solid(200, 80, 60, 4);
        var noColor = (byte[])color.Clone();
        Develop.ApplyInPlace(noColor, 4, 1, new DevelopSettings { Saturation = -100 });
        Check("tubería: sin saturación queda gris",
            noColor[0] == noColor[1] && noColor[1] == noColor[2],
            $"B{noColor[0]} G{noColor[1]} R{noColor[2]}");

        var curved = new byte[] { 64, 64, 64, 255, 64, 64, 64, 255 };
        Develop.ApplyInPlace(curved, 2, 1, new DevelopSettings
        {
            Curve = new[] { new CurvePoint(0, 0), new CurvePoint(64, 128), new CurvePoint(255, 255) },
        });
        Check("tubería: curva levanta medios", curved[0] is > 110 and < 150, $"64 → {curved[0]}");

        var preview = Develop.Downscale(Png(2000, 1000), 1600);
        Check("vista previa: lado máximo",
            preview.PixelWidth <= 1600 && preview.PixelWidth == 1600,
            $"{preview.PixelWidth}×{preview.PixelHeight}");

        var big = Png(1600, 1067);
        var full = new DevelopSettings { Exposure = 0.4, Temperature = 6800, Saturation = 15 };
        Develop.Apply(big, full);

        var watch = System.Diagnostics.Stopwatch.StartNew();
        for (int i = 0; i < 3; i++) Develop.Apply(big, full);
        watch.Stop();
        Log.AppendLine($"      vista previa 1600: {watch.ElapsedMilliseconds / 3.0:F0} ms");
    }

    /// <summary>Dos exportaciones con ajustes distintos; la de +1 EV sale más clara.</summary>
    private static void TestExport(string source, string work)
    {
        string sample = Path.Combine(Path.GetTempPath(), "sample40d.CR2");
        string photo = File.Exists(sample) ? sample : source;

        string plain = Path.Combine(work, "plana.jpg");
        string bright = Path.Combine(work, "clara.jpg");

        var watch = System.Diagnostics.Stopwatch.StartNew();
        JpegExporter.Export(photo, DevelopSettings.Default, plain);
        JpegExporter.Export(photo, new DevelopSettings { Exposure = 1 }, bright);
        watch.Stop();

        var first = LoadJpeg(plain);
        var second = LoadJpeg(bright);

        Check("exportar: archivo y tamaño",
            first is not null && second is not null &&
            first.PixelWidth == second.PixelWidth && first.PixelWidth > 0,
            first is null ? "no se pudo leer" : $"{first.PixelWidth}×{first.PixelHeight}");

        Check("exportar: +1 EV más claro",
            first is not null && second is not null && Mean(second) > Mean(first) + 15,
            first is null || second is null ? "sin datos" : $"{Mean(first):F0} → {Mean(second):F0}");

        Log.AppendLine($"      exportar dos veces: {watch.ElapsedMilliseconds} ms");
    }

    /// <summary>Guardar en otro formato no pisa: la segunda foto va a un nombre libre.</summary>
    private static void TestExportKeepsBoth(string source, string work)
    {
        string sample = Path.Combine(Path.GetTempPath(), "sample40d.CR2");
        string photo = File.Exists(sample) ? sample : source;

        string first = JpegExporter.FreeName(work, "doble");
        JpegExporter.Export(photo, DevelopSettings.Default, first);

        string second = JpegExporter.FreeName(work, "doble");
        JpegExporter.Export(photo, DevelopSettings.Default, second);

        string third = JpegExporter.FreeName(work, "doble");

        Check("exportar: no pisa, elige otro nombre",
            first.EndsWith("doble.jpg") && second.EndsWith("doble_2.jpg") && third.EndsWith("doble_3.jpg"),
            $"{Path.GetFileName(first)}, {Path.GetFileName(second)}, {Path.GetFileName(third)}");

        Check("exportar: quedan las dos fotos",
            File.Exists(first) && File.Exists(second) &&
            new FileInfo(first).Length > 0 && new FileInfo(second).Length > 0,
            $"{new FileInfo(first).Length} y {new FileInfo(second).Length} bytes");
    }

    /// <summary>La ventana lee los ajustes del .xmp y muestra la vista previa.</summary>
    private static void TestWindow(string jpeg, string database)
    {
        DeleteDatabase(database);
        XmpSidecar.Write(jpeg, new XmpMarks(3, "green", new[] { "prueba" }),
            new DevelopSettings { Exposure = 1.25, Saturation = 20 });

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

        window.UseCatalogForTest(database);
        window.Show();
        window.UpdateLayout();

        var done = new TaskCompletionSource();

        window.Dispatcher.InvokeAsync(async () =>
        {
            try
            {
                await window.OpenAsync(jpeg);
                done.SetResult();
            }
            catch (Exception ex)
            {
                done.SetException(ex);
            }
        });

        Wait(done.Task);

        Check("ventana: lee ajustes del xmp", Math.Abs(window.DevelopForTest.Exposure - 1.25) < 0.001,
            $"exposición {window.DevelopForTest.Exposure:0.00}");

        Check("ventana: vista previa", window.ViewerControl.Source?.PixelWidth == 320,
            $"{window.ViewerControl.Source?.PixelWidth} px");

        Check("ventana: panel visible", window.DevelopPanelForTest, "panel a la vista");

        // Copiar los ajustes de esta foto.
        window.CopyDevelopForTest();
        Check("ventana: copia ajustes",
            window.DevelopClipboardForTest is { } copy && Math.Abs(copy.Exposure - 1.25) < 0.001,
            string.Create(CultureInfo.InvariantCulture,
                $"{window.DevelopClipboardForTest?.Exposure ?? 0:0.00} EV"));

        // Aplicar a otra foto de la selección, sin perder sus marcas.
        string other = Path.Combine(Path.GetDirectoryName(jpeg)!, "otra.jpg");
        File.Copy(jpeg, other, overwrite: true);
        XmpSidecar.Write(other, new XmpMarks(4, "red", new[] { "otra" }),
            new DevelopSettings { Exposure = -1.0 });

        int failed = -1;
        RunOnWindow(window, async () =>
        {
            failed = await window.ApplyDevelopToSelectionForTestAsync(new[] { jpeg, other });
        });

        var applied = XmpSidecar.ReadDevelop(other);
        var keptMarks = XmpSidecar.Read(other);

        Check("selección: aplica los ajustes",
            failed == 0 && applied is not null && Math.Abs(applied.Exposure - 1.25) < 0.001,
            applied is null
                ? "no se pudo leer"
                : string.Create(CultureInfo.InvariantCulture, $"{applied.Exposure:0.00} EV, {failed} fallaron"));

        Check("selección: conserva las marcas",
            keptMarks is not null && keptMarks.Rating == 4 && keptMarks.Color == "red",
            keptMarks is null ? "se perdieron" : $"{keptMarks.Rating} estrellas, «{keptMarks.Color}»");

        // Pegar: se cambia el .xmp de esta foto y se vuelve a abrir.
        XmpSidecar.Write(jpeg, new XmpMarks(3, "green", new[] { "prueba" }), DevelopSettings.Default);
        RunOnWindow(window, () => window.OpenAsync(jpeg));
        window.PasteDevelopForTest();

        var pasted = XmpSidecar.ReadDevelop(jpeg);
        Check("ventana: pega ajustes",
            pasted is not null && Math.Abs(pasted.Exposure - 1.25) < 0.001,
            pasted is null
                ? "no se pudo leer"
                : string.Create(CultureInfo.InvariantCulture, $"{pasted.Exposure:0.00} EV"));

        window.Close();
        XmpSidecar.Write(jpeg, new XmpMarks(0, "", Array.Empty<string>()), DevelopSettings.Default);
    }

    private static BitmapSource Png(int width, int height)
    {
        var pixels = new byte[width * height * 4];
        for (int i = 0; i < pixels.Length; i += 4)
        {
            pixels[i] = 128;
            pixels[i + 1] = 128;
            pixels[i + 2] = 128;
            pixels[i + 3] = 255;
        }

        var bitmap = BitmapSource.Create(width, height, 96, 96, PixelFormats.Bgra32, null, pixels, width * 4);
        bitmap.Freeze();
        return bitmap;
    }

    private static byte[] Solid(byte b, byte g, byte r, int count)
    {
        var pixels = new byte[count * 4];
        for (int i = 0; i < pixels.Length; i += 4)
        {
            pixels[i] = b;
            pixels[i + 1] = g;
            pixels[i + 2] = r;
            pixels[i + 3] = 255;
        }

        return pixels;
    }

    private static BitmapSource? LoadJpeg(string path)
    {
        try
        {
            using var stream = File.OpenRead(path);
            var decoder = BitmapDecoder.Create(stream, BitmapCreateOptions.None, BitmapCacheOption.OnLoad);
            return decoder.Frames[0];
        }
        catch
        {
            return null;
        }
    }

    private static double Mean(BitmapSource image)
    {
        int stride = image.PixelWidth * 4;
        var pixels = new byte[stride * image.PixelHeight];
        image.CopyPixels(pixels, stride, 0);

        long sum = 0;
        for (int i = 0; i < pixels.Length; i += 4) sum += pixels[i + 2];

        return sum / (double)(pixels.Length / 4);
    }

    private static void Check(string name, bool ok, string detail)
    {
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(34) + detail);
        if (!ok) _failures++;
    }

    /// <summary>Corre una tarea en el hilo de la ventana y espera a que termine.</summary>
    private static void RunOnWindow(MainWindow window, Func<Task> action)
    {
        var done = new TaskCompletionSource();

        window.Dispatcher.InvokeAsync(async () =>
        {
            try
            {
                await action();
                done.SetResult();
            }
            catch (Exception ex)
            {
                done.SetException(ex);
            }
        });

        Wait(done.Task);
    }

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
        var encoder = new JpegBitmapEncoder { QualityLevel = 90 };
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
