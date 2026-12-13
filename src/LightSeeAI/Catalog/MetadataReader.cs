// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Globalization;
using System.IO;
using System.Text;

namespace LightSeeAI.Catalog;

/// <summary>Metadatos que el catálogo necesita. Los valores desconocidos son «—».</summary>
public sealed record PhotoMetadata(
    string Camera,
    string Lens,
    string Taken,
    string Iso,
    string Aperture,
    string Exposure,
    string Focal,
    int Width,
    int Height,
    int Orientation)
{
    public static readonly PhotoMetadata Empty = new("—", "—", "—", "—", "—", "—", "—", 0, 0, 1);

    /// <summary>Cámara y objetivo, sin guiones de relleno.</summary>
    public string Summary
    {
        get
        {
            var parts = new List<string>(2);
            if (Camera != "—") parts.Add(Camera);
            if (Lens != "—") parts.Add(Lens);
            return parts.Count == 0 ? "—" : string.Join("   ", parts);
        }
    }

    /// <summary>Cámara y ajustes, en una línea.</summary>
    public string Settings
    {
        get
        {
            var parts = new List<string>(6);
            if (Exposure != "—") parts.Add(Exposure);
            if (Aperture != "—") parts.Add(Aperture);
            if (Iso != "—") parts.Add("ISO " + Iso);
            if (Focal != "—") parts.Add(Focal);
            if (Taken != "—") parts.Add(Taken);
            return string.Join("   ", parts);
        }
    }

    public string Size => Width > 0 && Height > 0 ? $"{Width}×{Height}" : "—";
}

/// <summary>
/// Lee EXIF de un archivo TIFF o RAW con estructura TIFF (CR2, NEF, ARW, DNG, PEF…)
/// y de un JPEG, recorriendo las IFD del bloque EXIF. No necesita paquetes extra.
/// </summary>
public static class MetadataReader
{
    public static PhotoMetadata Read(string path)
    {
        try
        {
            using var file = File.OpenRead(path);
            using var tiff = OpenTiff(file);
            return tiff is null ? PhotoMetadata.Empty : Parse(tiff);
        }
        catch
        {
            return PhotoMetadata.Empty;
        }
    }

    /// <summary>Devuelve un flujo que empieza en la cabecera TIFF (archivo o bloque Exif de un JPEG).</summary>
    private static Stream? OpenTiff(FileStream file)
    {
        var head = new byte[2];
        if (file.Read(head, 0, 2) != 2) return null;

        bool tiffHeader = (head[0] == 'I' && head[1] == 'I') || (head[0] == 'M' && head[1] == 'M');
        if (tiffHeader)
        {
            file.Position = 0;
            return file;
        }

        if (head[0] != 0xFF || head[1] != 0xD8) return null;

        int length = (int)Math.Min(file.Length, 256 * 1024);
        if (length < 32) return null;

        var buffer = new byte[length];
        file.Position = 0;
        int read = 0;
        while (read < buffer.Length)
        {
            int n = file.Read(buffer, read, buffer.Length - read);
            if (n <= 0) break;
            read += n;
        }

        for (int i = 2; i + 10 < read; i++)
        {
            if (buffer[i] != 0xFF || buffer[i + 1] != 0xE1) continue;

            int segmentLength = (buffer[i + 2] << 8) | buffer[i + 3];
            if (segmentLength < 10) continue;
            if (buffer[i + 4] != 'E' || buffer[i + 5] != 'x' || buffer[i + 6] != 'i' ||
                buffer[i + 7] != 'f' || buffer[i + 8] != 0 || buffer[i + 9] != 0) continue;

            int start = i + 10;
            int size = i + 2 + segmentLength - start;
            if (size <= 8 || start + size > read) continue;

            return new MemoryStream(buffer, start, size, writable: false);
        }

        return null;
    }

    private static PhotoMetadata Parse(Stream stream)
    {
        var header = new byte[8];
        if (!ReadExact(stream, header)) return PhotoMetadata.Empty;

        bool little;
        if (header[0] == 'I' && header[1] == 'I') little = true;
        else if (header[0] == 'M' && header[1] == 'M') little = false;
        else return PhotoMetadata.Empty;

        if (U16(header, 2, little) != 42) return PhotoMetadata.Empty;

        uint ifd0Offset = U32(header, 4, little);
        var ifd0 = ReadIfd(stream, ifd0Offset, little);
        if (ifd0.Count == 0) return PhotoMetadata.Empty;

        // El puntero al bloque EXIF es un desplazamiento (tipo LONG o IFD).
        var exif = new Dictionary<ushort, Entry>();
        if (ifd0.TryGetValue(0x8769, out var pointer) && pointer.Type is 4 or 13 && pointer.Offset > 0)
        {
            exif = ReadIfd(stream, pointer.Offset, little);
        }

        string make = Text(stream, ifd0, little, 0x010F);
        string model = Text(stream, ifd0, little, 0x0110);

        string camera = "—";
        if (model.Length > 0 && make.Length > 0)
            camera = model.StartsWith(make, StringComparison.OrdinalIgnoreCase) ? model : make + " " + model;
        else if (model.Length > 0) camera = model;
        else if (make.Length > 0) camera = make;

        // La etiqueta estándar falta en muchas cámaras Canon viejas: el objetivo
        // está dentro de las notas del fabricante.
        string lens = Text(stream, exif, little, 0xA434);
        if (lens.Length == 0) lens = Text(stream, ifd0, little, 0x010D);
        if (lens.Length == 0) lens = ReadCanonLens(stream, exif, little);

        double? fNumber = Number(stream, exif, little, 0x829D);
        double? exposure = Number(stream, exif, little, 0x829A);
        double? iso = Number(stream, exif, little, 0x8827) ?? Number(stream, exif, little, 0x8833);
        double? focal = Number(stream, exif, little, 0x920A);

        string taken = Text(stream, exif, little, 0x9003);
        if (taken.Length == 0) taken = Text(stream, ifd0, little, 0x0132);

        int width = (int)(Number(stream, exif, little, 0xA002) ?? Number(stream, ifd0, little, 0x0100) ?? 0);
        int height = (int)(Number(stream, exif, little, 0xA003) ?? Number(stream, ifd0, little, 0x0101) ?? 0);
        int orientation = (int)(Number(stream, ifd0, little, 0x0112) ?? 1);

        return new PhotoMetadata(
            Dash(camera),
            Dash(lens),
            Dash(FormatDate(taken)),
            iso is null ? "—" : ((int)Math.Round(iso.Value)).ToString(CultureInfo.InvariantCulture),
            fNumber is null ? "—" : "f/" + fNumber.Value.ToString("0.#", CultureInfo.InvariantCulture),
            exposure is null ? "—" : FormatExposure(exposure.Value),
            focal is null ? "—" : focal.Value.ToString("0.#", CultureInfo.InvariantCulture) + " mm",
            width,
            height,
            orientation is >= 1 and <= 8 ? orientation : 1);
    }

    private static string FormatExposure(double seconds)
    {
        if (seconds <= 0) return "—";
        if (seconds >= 1) return seconds.ToString("0.#", CultureInfo.InvariantCulture) + " s";

        double inverse = 1.0 / seconds;
        return "1/" + Math.Round(inverse).ToString("0", CultureInfo.InvariantCulture) + " s";
    }

    /// <summary>"2026:12:12 10:30:45" → "2026-12-12 10:30".</summary>
    private static string FormatDate(string raw)
    {
        if (raw.Length >= 16 && raw[4] == ':' && raw[7] == ':')
        {
            return raw[..4] + "-" + raw.Substring(5, 2) + "-" + raw.Substring(8, 2) + " " + raw.Substring(11, 5);
        }

        return raw;
    }

    private static string Dash(string text) => string.IsNullOrWhiteSpace(text) ? "—" : text.Trim();

    private static string Text(Stream stream, IReadOnlyDictionary<ushort, Entry> map, bool little, ushort tag)
        => map.TryGetValue(tag, out var entry) ? TextOf(stream, entry, little) : "";

    private static string TextOf(Stream stream, Entry entry, bool little)
    {
        if (entry.Type != 2) return "";

        var bytes = Value(stream, entry, little);
        if (bytes.Length == 0) return "";

        int end = Array.IndexOf(bytes, (byte)0);
        if (end < 0) end = bytes.Length;

        return Encoding.UTF8.GetString(bytes, 0, end).Trim();
    }

    /// <summary>
    /// Objetivo desde las notas de fabricante de Canon (etiqueta 0x0095).
    /// Los offsets de esas notas pueden ser absolutos o relativos a su inicio;
    /// se prueban los dos y se acepta solo un texto que parezca un objetivo.
    /// </summary>
    private static string ReadCanonLens(Stream stream, IReadOnlyDictionary<ushort, Entry> exif, bool little)
    {
        if (!exif.TryGetValue(0x927C, out var note) || note.Type != 7) return "";

        long start = note.Offset;
        if (start <= 0 || start + 8 > stream.Length) return "";

        var head = new byte[5];
        stream.Position = start;
        if (!ReadExact(stream, head)) return "";

        // Las notas de Canon llevan la cabecera «Canon\0\0\0», o empiezan directo en la tabla.
        bool hasHeader = head[0] == 'C' && head[1] == 'a' && head[2] == 'n' && head[3] == 'o' && head[4] == 'n';

        long ifdStart = start + (hasHeader ? 8 : 0);
        var entries = ReadIfd(stream, ifdStart, little);
        if (!entries.TryGetValue(0x0095, out var lens)) return "";

        string text = TextOf(stream, lens, little);
        if (IsLensName(text)) return text;

        // Si el texto no aparece en el offset absoluto, las notas usan offsets propios.
        text = ReadAsciiAt(stream, start + lens.Offset, lens.Count);
        return IsLensName(text) ? text : "";
    }

    private static string ReadAsciiAt(Stream stream, long offset, uint count)
    {
        if (count < 2 || count > 256 || offset <= 0 || offset + count > stream.Length) return "";

        var bytes = new byte[count];
        stream.Position = offset;
        if (!ReadExact(stream, bytes)) return "";

        int end = Array.IndexOf(bytes, (byte)0);
        if (end < 0) end = bytes.Length;

        return Encoding.UTF8.GetString(bytes, 0, end).Trim();
    }

    private static bool IsLensName(string text)
    {
        if (text.Length < 3 || text.Length > 80) return false;

        int letters = 0;
        foreach (char c in text)
        {
            if (c < 32 || c > 126) return false;
            if (char.IsLetter(c)) letters++;
        }

        return letters >= 3;
    }

    private static double? Number(Stream stream, IReadOnlyDictionary<ushort, Entry> map, bool little, ushort tag)
        => map.TryGetValue(tag, out var entry) ? NumberValue(stream, entry, little) : null;

    private static double? NumberValue(Stream stream, Entry entry, bool little)
    {
        var bytes = Value(stream, entry, little);
        if (bytes.Length < 1) return null;

        // Los datos que se leen son SHORT (ISO, orientación), LONG (medidas) y RATIONAL
        // (tiempo, apertura, focal).
        return entry.Type switch
        {
            3 => bytes.Length >= 2 ? U16(bytes, 0, little) : null,
            4 => bytes.Length >= 4 ? U32(bytes, 0, little) : null,
            5 => bytes.Length >= 8 ? Rational(bytes, little) : null,
            _ => null,
        };
    }

    private static double? Rational(byte[] bytes, bool little)
    {
        uint numerator = U32(bytes, 0, little);
        uint denominator = U32(bytes, 4, little);
        return denominator == 0 ? null : (double)numerator / denominator;
    }

    private static bool ReadExact(Stream stream, byte[] buffer)
    {
        int read = 0;
        while (read < buffer.Length)
        {
            int n = stream.Read(buffer, read, buffer.Length - read);
            if (n <= 0) return false;
            read += n;
        }

        return true;
    }

    private static ushort U16(byte[] bytes, int offset, bool little)
        => little
            ? (ushort)(bytes[offset] | (bytes[offset + 1] << 8))
            : (ushort)((bytes[offset] << 8) | bytes[offset + 1]);

    private static uint U32(byte[] bytes, int offset, bool little)
        => little
            ? (uint)(bytes[offset] | (bytes[offset + 1] << 8) | (bytes[offset + 2] << 16) | (bytes[offset + 3] << 24))
            : (uint)((bytes[offset] << 24) | (bytes[offset + 1] << 16) | (bytes[offset + 2] << 8) | bytes[offset + 3]);

    private readonly record struct Entry(ushort Type, uint Count, long Offset, byte[] Inline);

    private static Dictionary<ushort, Entry> ReadIfd(Stream stream, long offset, bool little)
    {
        var map = new Dictionary<ushort, Entry>();

        if (offset <= 0 || offset + 2 > stream.Length) return map;

        stream.Position = offset;
        var countBytes = new byte[2];
        if (!ReadExact(stream, countBytes)) return map;

        int count = U16(countBytes, 0, little);
        if (count <= 0 || count > 1000) return map;

        var raw = new byte[count * 12];
        if (!ReadExact(stream, raw)) return map;

        for (int i = 0; i < count; i++)
        {
            int p = i * 12;
            ushort tag = U16(raw, p, little);
            ushort type = U16(raw, p + 2, little);
            uint length = U32(raw, p + 4, little);
            long valueOffset = U32(raw, p + 8, little);

            map[tag] = new Entry(type, length, valueOffset, raw[(p + 8)..(p + 12)]);
        }

        return map;
    }

    private static long TotalSize(Entry entry) => entry.Type switch
    {
        2 => entry.Count,
        3 => entry.Count * 2L,
        4 => entry.Count * 4L,
        5 => entry.Count * 8L,
        _ => 0,
    };

    private static byte[] Value(Stream stream, Entry entry, bool little)
    {
        long size = TotalSize(entry);
        if (size <= 0 || size > 8192) return Array.Empty<byte>();

        if (size <= 4)
        {
            return entry.Inline.Length >= size ? entry.Inline[..(int)size] : Array.Empty<byte>();
        }

        if (entry.Offset <= 0 || entry.Offset + size > stream.Length) return Array.Empty<byte>();

        var buffer = new byte[size];
        stream.Position = entry.Offset;
        return ReadExact(stream, buffer) ? buffer : Array.Empty<byte>();
    }
}
