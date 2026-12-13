// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Security.Cryptography;
using ImageMagick;
using Microsoft.ML.OnnxRuntime;
using Microsoft.ML.OnnxRuntime.Tensors;

namespace LightSeeAI.Ai;

/// <summary>
/// Sugiere palabras clave con MobileNetV2 (ImageNet, 1000 clases).
/// El modelo viene en el paquete; si falta, se baja una sola vez
/// y queda en %LOCALAPPDATA%\LightSeeAI\models.
/// Todo corre en el equipo: la foto no sale de la máquina.
/// </summary>
public static class Tagger
{
    /// <summary>URL fija a un commit, para que el archivo no cambie sin aviso.</summary>
    private const string ModelUrl =
        "https://media.githubusercontent.com/media/onnx/models/" +
        "4c46cd00fbdb7cd30b6c1c17ab54f2e1f4f7b177/validated/vision/classification/mobilenet/model/mobilenetv2-7.onnx";

    /// <summary>Licencia del modelo: Apache-2.0 (repositorio onnx/models).</summary>
    private const long ModelBytes = 14_246_826;

    private const string ModelSha256 = "c1c513582d56afceff8516c73804e484c81c6a830712ab6d682253f4a3cd042f";

    private const int Side = 224;

    private static readonly float[] Mean = { 0.485f, 0.456f, 0.406f };

    private static readonly float[] Std = { 0.229f, 0.224f, 0.225f };

    private static readonly SemaphoreSlim Gate = new(1, 1);

    private static readonly object SessionLock = new();

    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromMinutes(5) };

    private static InferenceSession? _session;

    private static bool _verified;

    public static string ModelFolder => Path.Combine(App.DataFolder, "models");

    public static string ModelPath => Path.Combine(ModelFolder, "mobilenetv2-7.onnx");

    /// <summary>El modelo que viene junto al ejecutable, si el paquete lo trae.</summary>
    public static string BundledModelPath => Path.Combine(
        AppContext.BaseDirectory, "models", "mobilenetv2-7.onnx");

    /// <summary>Verdadero cuando el modelo ya está en disco y fue comprobado.</summary>
    public static bool IsModelReady => _verified && File.Exists(ModelPath);

    /// <summary>Motivo del último fallo, para mostrarlo en la interfaz.</summary>
    public static string? LastError { get; private set; }

    /// <summary>Baja el modelo si falta y lo comprueba. No tira excepciones.</summary>
    public static async Task<bool> EnsureModelAsync(IProgress<double>? progress = null)
    {
        if (IsModelReady) return true;

        await Gate.WaitAsync().ConfigureAwait(false);
        try
        {
            if (IsModelReady) return true;

            if (!File.Exists(ModelPath) || new FileInfo(ModelPath).Length != ModelBytes)
            {
                if (!CopyBundled() && !await DownloadAsync(progress).ConfigureAwait(false)) return false;
            }

            _verified = await Task.Run(() => Hashes()).ConfigureAwait(false);
            if (_verified) LastError = null;
            return _verified;
        }
        catch (Exception ex)
        {
            LastError = ex.Message;
            Debug.WriteLine(ex);
            return false;
        }
        finally
        {
            Gate.Release();
        }
    }

    /// <summary>Las mejores etiquetas para una foto. Lista vacía si algo falla.</summary>
    public static async Task<IReadOnlyList<(string Name, float Score)>> SuggestAsync(
        string imagePath, int count = 5)
    {
        try
        {
            if (!await EnsureModelAsync().ConfigureAwait(false))
            {
                return Array.Empty<(string, float)>();
            }

            return await Task.Run(() => Classify(imagePath, count)).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            LastError = ex.Message;
            Debug.WriteLine(ex);
            return Array.Empty<(string, float)>();
        }
    }

    /// <summary>Copia el modelo del paquete a la carpeta local. Falso si no viene.</summary>
    private static bool CopyBundled()
    {
        try
        {
            if (!File.Exists(BundledModelPath)) return false;
            if (new FileInfo(BundledModelPath).Length != ModelBytes) return false;

            Directory.CreateDirectory(ModelFolder);
            File.Copy(BundledModelPath, ModelPath, overwrite: true);
            return true;
        }
        catch (Exception ex)
        {
            Debug.WriteLine(ex);
            return false;
        }
    }

    private static bool Hashes()
    {
        try
        {
            if (new FileInfo(ModelPath).Length != ModelBytes) return false;

            using var stream = File.OpenRead(ModelPath);
            byte[] hash = SHA256.HashData(stream);
            return string.Equals(Convert.ToHexString(hash), ModelSha256, StringComparison.OrdinalIgnoreCase);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(ex);
            return false;
        }
    }

    private static async Task<bool> DownloadAsync(IProgress<double>? progress)
    {
        string part = ModelPath + ".part";

        try
        {
            Directory.CreateDirectory(ModelFolder);

            using var response = await Http
                .GetAsync(ModelUrl, HttpCompletionOption.ResponseHeadersRead)
                .ConfigureAwait(false);
            response.EnsureSuccessStatusCode();

            long total = response.Content.Headers.ContentLength ?? ModelBytes;

            await using (var source = await response.Content.ReadAsStreamAsync().ConfigureAwait(false))
            await using (var target = File.Create(part))
            {
                var buffer = new byte[81920];
                long done = 0;

                while (true)
                {
                    int read = await source.ReadAsync(buffer).ConfigureAwait(false);
                    if (read == 0) break;

                    await target.WriteAsync(buffer.AsMemory(0, read)).ConfigureAwait(false);
                    done += read;
                    progress?.Report(Math.Clamp((double)done / total, 0, 1));
                }
            }

            if (new FileInfo(part).Length != ModelBytes)
            {
                File.Delete(part);
                return false;
            }

            File.Move(part, ModelPath, overwrite: true);
            progress?.Report(1);
            return true;
        }
        catch (Exception ex)
        {
            LastError = ex.Message;
            Debug.WriteLine(ex);
            TryDelete(part);
            return false;
        }
    }

    private static void TryDelete(string path)
    {
        try
        {
            if (File.Exists(path)) File.Delete(path);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(ex);
        }
    }

    private static InferenceSession? Session()
    {
        lock (SessionLock)
        {
            if (_session is not null) return _session;

            try
            {
                _session = new InferenceSession(ModelPath);
                return _session;
            }
            catch (Exception ex)
            {
                Debug.WriteLine(ex);
                return null;
            }
        }
    }

    private static IReadOnlyList<(string Name, float Score)> Classify(string imagePath, int count)
    {
        var session = Session();
        if (session is null) return Array.Empty<(string, float)>();

        string inputName = session.InputMetadata.Keys.First();
        float[] pixels = Preprocess(imagePath);

        var tensor = new DenseTensor<float>(pixels, new[] { 1, 3, Side, Side });

        using var results = session.Run(new[] { NamedOnnxValue.CreateFromTensor(inputName, tensor) });
        float[] scores = results.First().AsEnumerable<float>().ToArray();

        if (scores.Length != ImageNetLabels.Names.Length)
        {
            Debug.WriteLine($"Salida inesperada: {scores.Length} valores.");
            return Array.Empty<(string, float)>();
        }

        float[] probabilities = ToProbabilities(scores);

        return Enumerable.Range(0, probabilities.Length)
            .OrderByDescending(index => probabilities[index])
            .Take(Math.Clamp(count, 1, 20))
            .Select(index => (ImageNetLabels.Names[index], probabilities[index]))
            .ToList();
    }

    /// <summary>El modelo puede devolver puntajes o probabilidades; se aceptan las dos.</summary>
    private static float[] ToProbabilities(float[] scores)
    {
        double sum = scores.Sum(value => (double)value);
        bool normalized = Math.Abs(sum - 1.0) < 0.01 && scores.All(value => value is >= 0 and <= 1);

        if (normalized) return scores;

        float max = scores.Max();
        var result = new float[scores.Length];
        double total = 0;

        for (int i = 0; i < scores.Length; i++)
        {
            result[i] = MathF.Exp(scores[i] - max);
            total += result[i];
        }

        for (int i = 0; i < result.Length; i++) result[i] = (float)(result[i] / total);

        return result;
    }

    /// <summary>Recorta al centro y arma el tensor NCHW normalizado.</summary>
    private static float[] Preprocess(string imagePath)
    {
        using var image = new MagickImage(imagePath);

        image.AutoOrient();
        image.ResetPage();   // sin esto, un RAW girado recorta de menos

        double scale = (double)Side / Math.Min(image.Width, image.Height);
        int width = Math.Max(Side, (int)Math.Round(image.Width * scale));
        int height = Math.Max(Side, (int)Math.Round(image.Height * scale));

        image.Resize((uint)width, (uint)height);
        image.ResetPage();
        image.Crop(Side, Side, Gravity.Center);
        image.ResetPage();

        if (image.Width != Side || image.Height != Side)
        {
            image.Resize((uint)Side, (uint)Side);
        }

        image.Depth = 8;
        image.ColorSpace = ColorSpace.sRGB;

        byte[] rgb = image.ToByteArray(MagickFormat.Rgb);
        int plane = Side * Side;

        if (rgb.Length < plane * 3)
        {
            throw new InvalidOperationException($"Píxeles incompletos: {rgb.Length} bytes.");
        }

        var data = new float[plane * 3];

        for (int i = 0; i < plane; i++)
        {
            for (int channel = 0; channel < 3; channel++)
            {
                float value = rgb[i * 3 + channel] / 255f;
                data[channel * plane + i] = (value - Mean[channel]) / Std[channel];
            }
        }

        return data;
    }
}
