// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Windows.Media.Imaging;

namespace LightSeeAI.Imaging;

/// <summary>
/// Exporta un JPEG a tamaño completo. Lee el RAW otra vez en sRGB, aplica los
/// ajustes y escribe el archivo. El original nunca se toca.
/// </summary>
public static class JpegExporter
{
    public static void Export(string photoPath, DevelopSettings settings, string targetPath, int quality = 92)
    {
        // Sin conversión al monitor: el archivo va en sRGB, que es lo que espera el JPEG.
        var working = RawLoader.Load(photoPath, colorManaged: false).Image;
        var developed = Develop.Apply(working, settings);

        string temp = targetPath + ".tmp";

        var encoder = new JpegBitmapEncoder { QualityLevel = Math.Clamp(quality, 1, 100) };
        encoder.Frames.Add(BitmapFrame.Create(developed));

        using (var stream = File.Create(temp))
        {
            encoder.Save(stream);
        }

        // Reemplazo al final: si algo falla, no queda un JPEG a medias.
        File.Move(temp, targetPath, overwrite: true);
    }

    /// <summary>
    /// Nombre libre para exportar sin pisar otra foto: «foto.jpg», «foto_2.jpg»,
    /// «foto_3.jpg»… Devuelve la ruta completa.
    /// </summary>
    public static string FreeName(string folder, string name)
    {
        string target = Path.Combine(folder, name + ".jpg");

        for (int i = 2; File.Exists(target); i++)
        {
            target = Path.Combine(folder, $"{name}_{i}.jpg");
        }

        return target;
    }
}
