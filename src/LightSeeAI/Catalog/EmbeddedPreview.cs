// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;

namespace LightSeeAI.Catalog;

/// <summary>Un JPEG dentro de un archivo mayor (la vista previa que guarda la cámara).</summary>
public readonly record struct JpegSlice(byte[] Data, int Offset, int Length)
{
    public MemoryStream Open() => new(Data, Offset, Length, writable: false);
}

/// <summary>
/// Busca el JPEG más grande incrustado en un RAW. Es la vista previa que ya generó
/// la cámara, así que leerla cuesta milisegundos en lugar de un revelado completo.
/// </summary>
public static class EmbeddedPreview
{
    private const int MinimumLength = 4096;

    public static JpegSlice? Extract(string path)
    {
        byte[] data = File.ReadAllBytes(path);
        return Find(data);
    }

    private static JpegSlice? Find(byte[] data)
    {
        int bestStart = -1;
        int bestLength = 0;

        int i = 0;
        while (i + 3 < data.Length)
        {
            if (data[i] == 0xFF && data[i + 1] == 0xD8 && LooksLikeJpeg(data, i))
            {
                int end = FindEnd(data, i);
                if (end > 0)
                {
                    int length = end - i;
                    if (length > bestLength)
                    {
                        bestLength = length;
                        bestStart = i;
                    }

                    i = end;
                    continue;
                }
            }

            i++;
        }

        if (bestStart < 0 || bestLength < MinimumLength) return null;

        return new JpegSlice(data, bestStart, bestLength);
    }

    private static bool LooksLikeJpeg(byte[] data, int start)
    {
        if (start + 3 >= data.Length || data[start + 2] != 0xFF) return false;

        byte marker = data[start + 3];
        return marker is 0xE0 or 0xE1 or 0xE2 or 0xDB or 0xEE or 0xC0 or 0xC1 or 0xC2 or 0xC4;
    }

    /// <summary>Recorre los segmentos del JPEG y devuelve la posición siguiente al fin (FFD9).</summary>
    private static int FindEnd(byte[] data, int start)
    {
        int p = start + 2;

        while (p + 3 < data.Length)
        {
            if (data[p] != 0xFF)
            {
                p++;
                continue;
            }

            byte marker = data[p + 1];

            if (marker == 0xFF)
            {
                p++;
                continue;
            }

            // Byte escapado dentro de los datos de la imagen.
            if (marker == 0x00)
            {
                p += 2;
                continue;
            }

            if (marker == 0xD9) return p + 2;

            // Marcadores sin longitud: reinicio y TEM.
            if (marker == 0x01 || marker is >= 0xD0 and <= 0xD7)
            {
                p += 2;
                continue;
            }

            // Un marcador de fin sin datos antes: el JPEG está cortado.
            if (marker == 0xD8) return -1;

            int segmentLength = (data[p + 2] << 8) | data[p + 3];
            if (segmentLength < 2) return -1;

            p += 2 + segmentLength;
        }

        return -1;
    }
}
