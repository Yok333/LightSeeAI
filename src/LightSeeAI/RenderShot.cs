// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace LightSeeAI;

/// <summary>
/// Dibuja la ventana completa fuera de la pantalla y la guarda en PNG.
/// Sirve para revisar la interfaz sin abrir ventanas en el escritorio del usuario.
/// </summary>
public static class RenderShot
{
    public static int Run(string input, string pngPath)
    {
        try
        {
            var window = CreateWindow();
            window.Show();
            window.LoadForTest(input);
            window.UpdateLayout();
            Save(window, pngPath);
            window.Close();
            return 0;
        }
        catch (Exception ex)
        {
            File.WriteAllText(pngPath + ".error.txt", ex.ToString());
            return 1;
        }
    }

    /// <summary>Dibuja el aviso de archivo existente, para revisar sus botones.</summary>
    public static int RunExportExists(string pngPath)
    {
        try
        {
            var dialog = ExportExistsDialog.CreateForTest("IMG_0001.jpg", "IMG_0001_2.jpg");
            dialog.Show();
            dialog.UpdateLayout();
            Save(dialog, pngPath);
            dialog.Close();
            return 0;
        }
        catch (Exception ex)
        {
            File.WriteAllText(pngPath + ".error.txt", ex.ToString());
            return 1;
        }
    }

    public static int RunFolder(string folder, string pngPath, string? search = null)
        => RunStrip(folder, pngPath, search, strip: false);

    /// <summary>Igual que RunFolder, con el carrusel de abajo a la vista.</summary>
    public static int RunFilmstrip(string folder, string pngPath)
        => RunStrip(folder, pngPath, null, strip: true);

    private static int RunStrip(string folder, string pngPath, string? search, bool strip)
    {
        try
        {
            var window = CreateWindow();
            window.Show();
            window.UpdateLayout();
            window.LoadFolderForTest(folder);

            if (!string.IsNullOrEmpty(search)) window.SearchForTest(search);
            if (strip) window.ShowFilmstripForTest();

            window.UpdateLayout();
            Save(window, pngPath);
            window.Close();
            return 0;
        }
        catch (Exception ex)
        {
            File.WriteAllText(pngPath + ".error.txt", ex.ToString());
            return 1;
        }
    }

    private static MainWindow CreateWindow() => new()
    {
        Width = 1240,
        Height = 820,
        WindowStartupLocation = WindowStartupLocation.Manual,
        Left = -4000,
        Top = -300,
        ShowInTaskbar = false,
        ShowActivated = false,
    };

    private static void Save(Window window, string pngPath)
    {
        int width = (int)Math.Round(window.ActualWidth);
        int height = (int)Math.Round(window.ActualHeight);
        if (width <= 0 || height <= 0)
        {
            width = 1240;
            height = 820;
        }

        var visual = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
        visual.Render(window);

        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(visual));
        using var stream = File.Create(pngPath);
        encoder.Save(stream);
    }
}
