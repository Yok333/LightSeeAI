// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using LightSeeAI.Imaging;

namespace LightSeeAI.Catalog;

/// <summary>Lee una carpeta (sin subcarpetas) y arma miniaturas en paralelo.</summary>
public static class FolderIndexer
{
    private static readonly HashSet<string> IndexedExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".jpg", ".jpeg", ".png",
    };

    static FolderIndexer()
    {
        foreach (string extension in RawLoader.Extensions) IndexedExtensions.Add(extension);
    }

    public static bool IsSupported(string path) => IndexedExtensions.Contains(System.IO.Path.GetExtension(path));

    /// <summary>Rutas de las fotos de una carpeta, en orden por nombre. Solo texto.</summary>
    public static List<string> Enumerate(string folder)
    {
        var paths = new List<string>();

        foreach (string path in Directory.EnumerateFiles(folder))
        {
            // Ruta completa y con el mismo separador siempre, para que el catálogo
            // reconozca la foto venga la carpeta con / o con \\.
            if (IsSupported(path)) paths.Add(System.IO.Path.GetFullPath(path));
        }

        paths.Sort((a, b) => string.Compare(
            System.IO.Path.GetFileName(a), System.IO.Path.GetFileName(b), StringComparison.OrdinalIgnoreCase));
        return paths;
    }

    /// <summary>
    /// Recorre las fotos con varios hilos y deja cada miniatura en la caché de disco.
    /// No guarda imágenes en memoria. <paramref name="completed"/> se llama desde el
    /// hilo de trabajo de cada foto.
    /// </summary>
    public static async Task RunAsync(
        IReadOnlyList<string> paths,
        Action<string, ThumbResult?, Exception?> completed,
        CancellationToken token)
    {
        int parallelism = Math.Clamp(Environment.ProcessorCount / 2, 2, 4);

        var options = new ParallelOptions
        {
            MaxDegreeOfParallelism = parallelism,
            CancellationToken = token,
        };

        await Parallel.ForEachAsync(paths, options, (path, ct) =>
        {
            try
            {
                var result = ThumbnailBuilder.EnsureCached(path, ct);
                completed(path, result, null);
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception ex)
            {
                completed(path, null, ex);
            }

            return ValueTask.CompletedTask;
        });
    }
}
