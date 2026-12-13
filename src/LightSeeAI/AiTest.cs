// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.Globalization;
using System.IO;
using LightSeeAI.Ai;

namespace LightSeeAI;

/// <summary>
/// Prueba del etiquetado con IA local: baja el modelo si falta, clasifica una
/// imagen y escribe el resultado en un txt. Sale con 0 si todo pasa.
/// </summary>
public static class AiTest
{
    public static int Run(string imagePath, string outPath)
    {
        var lines = new List<string>();
        int code = RunAsync(imagePath, lines).GetAwaiter().GetResult();
        File.WriteAllLines(outPath, lines);
        return code;
    }

    private static async Task<int> RunAsync(string imagePath, List<string> lines)
    {
        if (!File.Exists(imagePath))
        {
            lines.Add($"FALLA imagen              {imagePath} no existe");
            lines.Add("resultado   con fallas");
            return 1;
        }

        bool ready = Tagger.IsModelReady;

        var watch = Stopwatch.StartNew();
        var progress = new Progress<double>(value => lines.Add(
            "modelo: " + value.ToString("P0", CultureInfo.InvariantCulture)));

        bool ok = await Tagger.EnsureModelAsync(progress).ConfigureAwait(false);
        watch.Stop();

        lines.Add($"modelo                    {(ok ? "sí" : "no")}");
        lines.Add($"archivo                   {Tagger.ModelPath}");
        lines.Add($"bytes                     {(File.Exists(Tagger.ModelPath) ? new FileInfo(Tagger.ModelPath).Length : 0)}");
        lines.Add($"ya estaba                {(ready ? "sí" : "no")}");
        lines.Add($"descarga                  {watch.ElapsedMilliseconds} ms");
        if (Tagger.LastError is { Length: > 0 } error) lines.Add($"error                     {error}");

        if (!ok)
        {
            lines.Add("FALLA modelo              no se pudo bajar ni comprobar");
            lines.Add("resultado   con fallas");
            return 1;
        }

        var watchTags = Stopwatch.StartNew();
        var tags = await Tagger.SuggestAsync(imagePath, 5).ConfigureAwait(false);
        watchTags.Stop();

        lines.Add($"imagen                    {Path.GetFileName(imagePath)}");
        lines.Add($"tiempo                    {watchTags.ElapsedMilliseconds} ms");

        if (tags.Count == 0)
        {
            if (Tagger.LastError is { Length: > 0 } tagError) lines.Add($"error                     {tagError}");
            lines.Add("FALLA etiquetas           lista vacía");
            lines.Add("resultado   con fallas");
            return 1;
        }

        foreach (var (name, score) in tags)
        {
            lines.Add($"PASA  etiqueta            {name} {score.ToString("P1", CultureInfo.InvariantCulture)}");
        }

        lines.Add("resultado   todo pasa");
        return 0;
    }
}
