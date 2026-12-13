// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using LightSeeAI.Catalog;

namespace LightSeeAI;

/// <summary>
/// Indexa una carpeta sin abrir ventana y escribe el resultado en texto.
/// Sirve para comprobar metadatos, miniaturas y tiempos de forma reproducible.
/// </summary>
public static class IndexTest
{
    public static int Run(string folder, string? textPath)
    {
        var report = new StringBuilder();

        try
        {
            var watch = Stopwatch.StartNew();
            var photos = FolderIndexer.Enumerate(folder);
            double enumerateMs = watch.Elapsed.TotalMilliseconds;

            var lines = new List<string>(photos.Count);
            var gate = new object();
            int ok = 0, failed = 0, cached = 0;
            double thumbMs = 0;

            watch.Restart();

            Task.Run(async () =>
            {
                await FolderIndexer.RunAsync(photos, (path, result, error) =>
                {
                    lock (gate)
                    {
                        if (error is not null || result is null || !result.Ready)
                        {
                            failed++;
                        }
                        else
                        {
                            ok++;
                            if (result.FromCache) cached++;

                            // Para comprobar la miniatura se lee de la caché, sin retenerla.
                            ThumbnailCache.TryLoad(path, out var thumb);
                            string size = thumb is null ? "-" : $"{thumb.PixelWidth}x{thumb.PixelHeight}";

                            lines.Add(string.Join("\t",
                                Path.GetFileName(path),
                                size,
                                result.Metadata.Camera,
                                result.Metadata.Lens,
                                result.Metadata.Exposure,
                                result.Metadata.Aperture,
                                result.Metadata.Iso,
                                result.Metadata.Focal,
                                result.Metadata.Taken,
                                result.Metadata.Size,
                                result.Metadata.Orientation.ToString(CultureInfo.InvariantCulture)));
                        }
                    }
                }, CancellationToken.None);
            }).GetAwaiter().GetResult();

            double totalMs = watch.Elapsed.TotalMilliseconds;
            if (photos.Count > 0) thumbMs = totalMs / photos.Count;

            lines.Sort(StringComparer.OrdinalIgnoreCase);

            report.AppendLine("folder      " + folder);
            report.AppendLine("photos      " + photos.Count);
            report.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "thumbnails  ok {0}  failed {1}  from cache {2}", ok, failed, cached));
            report.AppendLine(string.Format(CultureInfo.InvariantCulture,
                "timing      enumerate {0:F0} ms  index {1:F0} ms  per photo {2:F1} ms",
                enumerateMs, totalMs, thumbMs));
            report.AppendLine("cache dir   " + ThumbnailCache.Root);
            report.AppendLine();
            report.AppendLine("file\tthumb\tcamera\tlens\texposure\taperture\tiso\tfocal\ttaken\tsize\torientation");

            foreach (string line in lines) report.AppendLine(line);

            if (textPath is not null)
            {
                File.WriteAllText(textPath, report.ToString());
            }

            return failed == 0 ? 0 : 2;
        }
        catch (Exception ex)
        {
            string message = "index error: " + ex;
            if (textPath is not null)
            {
                File.WriteAllText(textPath, message);
            }

            return 1;
        }
    }
}
