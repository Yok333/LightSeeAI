// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using System.Xml.Linq;
using LightSeeAI.Catalog;
using LightSeeAI.Imaging;

namespace LightSeeAI;

/// <summary>
/// Prueba del .xmp: comprueba que LightSeeAI escribe el formato de Adobe,
/// que lo vuelve a leer entero, que entiende un archivo escrito por Lightroom
/// y que marcar una foto no borra sus ajustes.
/// </summary>
public static class XmpCheckTest
{
    private static readonly StringBuilder Log = new();
    private static int _failures;
    private static int _warnings;

    private static readonly XNamespace Rdf = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
    private static readonly XNamespace Xmp = "http://ns.adobe.com/xap/1.0/";
    private static readonly XNamespace Dc = "http://purl.org/dc/elements/1.1/";
    private static readonly XNamespace Crs = "http://ns.adobe.com/camera-raw-settings/1.0/";
    private static readonly XNamespace Meta = "adobe:ns:meta/";
    private static readonly XNamespace Photoshop = "http://ns.adobe.com/photoshop/1.0/";

    /// <summary>Archivo .xmp tal como lo escribe Lightroom Classic.</summary>
    private const string LightroomSample = """
        <?xpacket begin="{BOM}" id="W5M0MpCehiHzreSzNTczkc9d"?>
        <x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Adobe XMP Core 5.6-c140 79.160451">
         <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
          <rdf:Description rdf:about=""
            xmlns:xmp="http://ns.adobe.com/xap/1.0/"
            xmlns:dc="http://purl.org/dc/elements/1.1/"
            xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
            xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"
            xmp:Rating="3"
            xmp:Label="Red"
            xmp:CreatorTool="Adobe Photoshop Lightroom Classic 13.2"
            crs:Version="16.0"
            crs:ProcessVersion="11.0"
            crs:WhiteBalance="Custom"
            crs:Exposure2012="-1.25"
            crs:Temperature="4800"
            crs:Tint="-10"
            crs:Saturation="5"
            photoshop:DateCreated="2025-08-14T18:22:31">
           <dc:subject>
            <rdf:Bag>
             <rdf:li>retrato</rdf:li>
             <rdf:li>estudio</rdf:li>
            </rdf:Bag>
           </dc:subject>
           <crs:ToneCurvePV2012>
            <rdf:Seq>
             <rdf:li>0, 0</rdf:li>
             <rdf:li>32, 24</rdf:li>
             <rdf:li>192, 210</rdf:li>
             <rdf:li>255, 255</rdf:li>
            </rdf:Seq>
           </crs:ToneCurvePV2012>
          </rdf:Description>
         </rdf:RDF>
        </x:xmpmeta>
        <?xpacket end="w"?>
        """;

    public static int Run(string workFolder, string outPath)
    {
        Log.Clear();
        _failures = 0;
        _warnings = 0;

        string work = string.IsNullOrWhiteSpace(workFolder)
            ? Path.Combine(Path.GetTempPath(), "lightseeai-xmptest")
            : workFolder;

        try
        {
            DeleteFolder(work);
            Directory.CreateDirectory(work);

            string photo = Path.Combine(work, "IMG_0001.CR2");
            File.WriteAllBytes(photo, new byte[] { 0x49, 0x49, 0x2A, 0x00 });

            var curve = new[]
            {
                new CurvePoint(0, 0),
                new CurvePoint(64, 40),
                new CurvePoint(255, 255),
            };

            var marks = new XmpMarks(4, "blue", new[] { "playa", "verano" });
            var develop = new DevelopSettings
            {
                Exposure = -0.75,
                Temperature = 5400,
                Tint = 12,
                Saturation = -8,
                Curve = curve,
            };

            RoundTrip(photo, marks, develop);
            ReadRawXml(photo);
            CheckExifTool(photo);
            ReadLightroomSample(work);
            KeepForeignFields(work);
            EdgeCases(work, photo, marks, develop);
        }
        catch (Exception ex)
        {
            Log.AppendLine("FALLA excepción no prevista         " + ex.GetType().Name + ": " + ex.Message);
            _failures++;
        }

        Log.AppendLine();
        Log.AppendLine("carpeta     " + work);
        if (_warnings > 0) Log.AppendLine("avisos      " + _warnings);
        Log.AppendLine("resultado   " + (_failures == 0 ? "todo pasa" : _failures + " falla(s)"));

        try
        {
            if (!string.IsNullOrWhiteSpace(outPath)) File.WriteAllText(outPath, Log.ToString());
        }
        catch
        {
            // El informe igual se puede ver en la consola.
        }

        return _failures == 0 ? 0 : 1;
    }

    // ------------------------------------------------------------ escritura y lectura

    private static void RoundTrip(string photo, XmpMarks marks, DevelopSettings develop)
    {
        bool written = XmpSidecar.Write(photo, marks, develop);
        Check("escribir el .xmp", written, XmpSidecar.PathFor(photo));

        var read = XmpSidecar.Read(photo);
        Check("leer: estrellas y color",
            read is not null && read.Rating == marks.Rating && read.Color == marks.Color,
            read is null ? "sin marcas" : $"estrellas {read.Rating}, color «{read.Color}»");

        Check("leer: palabras clave",
            read is not null && Same(read.Keywords, marks.Keywords),
            read is null ? "sin marcas" : string.Join(", ", read.Keywords));

        var back = XmpSidecar.ReadDevelop(photo);
        Check("leer: exposición y balance",
            back is not null &&
            Near(back.Exposure, develop.Exposure) &&
            Near(back.Temperature, develop.Temperature) &&
            Near(back.Tint, develop.Tint) &&
            Near(back.Saturation, develop.Saturation),
            back is null ? "sin ajustes" : Describe(back));

        Check("leer: curva",
            back is not null && sameCurve(back.EffectiveCurve, develop.Curve),
            back is null ? "sin ajustes" : Points(back.EffectiveCurve));

        static bool sameCurve(IReadOnlyList<CurvePoint> a, IReadOnlyList<CurvePoint> b) =>
            a.Count == b.Count && a.Zip(b).All(pair => Near(pair.First.X, pair.Second.X) && Near(pair.First.Y, pair.Second.Y));
    }

    private static void ReadRawXml(string photo)
    {
        string path = XmpSidecar.PathFor(photo);
        string text = File.ReadAllText(path);

        // Adobe no pone declaración XML: el paquete arranca en <?xpacket?>
        Check("archivo: sin declaración XML, como Adobe",
            !text.Contains("<?xml", StringComparison.Ordinal),
            text.Contains("<?xml", StringComparison.Ordinal) ? "tiene declaración" : "sin declaración");

        var doc = XDocument.Load(path);
        Check("raíz: xmpmeta de Adobe", doc.Root?.Name == Meta + "xmpmeta", doc.Root?.Name.ToString() ?? "sin raíz");

        var description = doc.Descendants(Rdf + "Description").FirstOrDefault();
        Check("rdf:Description con rdf:about",
            description is not null && (string?)description.Attribute(Rdf + "about") == "",
            description is null ? "no está" : "rdf:about=\"\"");

        Check("xmp:Rating", (string?)description?.Attribute(Xmp + "Rating") == "4",
            (string?)description?.Attribute(Xmp + "Rating") ?? "falta");

        Check("xmp:Label con el nombre de Adobe", (string?)description?.Attribute(Xmp + "Label") == "Blue",
            (string?)description?.Attribute(Xmp + "Label") ?? "falta");

        var words = doc.Descendants(Dc + "subject")
            .Elements(Rdf + "Bag")
            .Elements(Rdf + "li")
            .Select(item => item.Value)
            .ToList();

        Check("dc:subject como rdf:Bag de rdf:li",
            Same(words, new[] { "playa", "verano" }),
            words.Count == 0 ? "falta" : string.Join(", ", words));

        Check("crs:Exposure2012", (string?)description?.Attribute(Crs + "Exposure2012") == "-0.75",
            (string?)description?.Attribute(Crs + "Exposure2012") ?? "falta");

        Check("crs:Temperature", (string?)description?.Attribute(Crs + "Temperature") == "5400",
            (string?)description?.Attribute(Crs + "Temperature") ?? "falta");

        Check("crs:Tint", (string?)description?.Attribute(Crs + "Tint") == "12",
            (string?)description?.Attribute(Crs + "Tint") ?? "falta");

        Check("crs:Saturation", (string?)description?.Attribute(Crs + "Saturation") == "-8",
            (string?)description?.Attribute(Crs + "Saturation") ?? "falta");

        var points = description?
            .Element(Crs + "ToneCurvePV2012")?
            .Element(Rdf + "Seq")?
            .Elements(Rdf + "li")
            .Select(item => item.Value)
            .ToList();

        Check("crs:ToneCurvePV2012 como rdf:Seq",
            points is { Count: 3 } && points[0] == "0, 0" && points[1] == "64, 40" && points[2] == "255, 255",
            points is null ? "falta" : string.Join(" | ", points));

        Check("namespaces xmp, dc y crs declarados",
            (string?)description?.Attribute(XNamespace.Xmlns + "xmp") == Xmp.NamespaceName &&
            (string?)description?.Attribute(XNamespace.Xmlns + "dc") == Dc.NamespaceName &&
            (string?)description?.Attribute(XNamespace.Xmlns + "crs") == Crs.NamespaceName,
            string.Join(", ",
                ((string?)description?.Attribute(XNamespace.Xmlns + "xmp")) ?? "-",
                ((string?)description?.Attribute(XNamespace.Xmlns + "dc")) ?? "-",
                ((string?)description?.Attribute(XNamespace.Xmlns + "crs")) ?? "-"));

        Check("cabecera y pie xpacket",
            text.StartsWith("<?xpacket begin=", StringComparison.Ordinal) &&
            text.Contains("<?xpacket end=\"w\"?>", StringComparison.Ordinal),
            text.StartsWith("<?xpacket begin=", StringComparison.Ordinal) ? "presente" : "falta");
    }

    // ------------------------------------------------------------ lector externo

    private static void CheckExifTool(string photo)
    {
        if (!TryRun("exiftool", "-ver", out string version) || version.Trim().Length == 0)
        {
            Info("exiftool no está instalado; se saltea la validación externa");
            return;
        }

        Info("exiftool " + version.Trim());

        string arguments = $"-G1 -XMP:all -crs:all \"{photo}\"";
        if (!TryRun("exiftool", arguments, out string output))
        {
            Check("exiftool lee el .xmp", false, "no se pudo ejecutar");
            return;
        }

        Check("exiftool: xmp:Rating", output.Contains("XMP-xmp:Rating", StringComparison.OrdinalIgnoreCase), FirstLine(output, "Rating"));
        Check("exiftool: dc:Subject", output.Contains("XMP-dc:Subject", StringComparison.OrdinalIgnoreCase), FirstLine(output, "Subject"));
        Check("exiftool: crs:Exposure2012", output.Contains("XMP-crs:Exposure2012", StringComparison.OrdinalIgnoreCase), FirstLine(output, "Exposure2012"));
    }

    private static bool TryRun(string command, string arguments, out string output)
    {
        output = "";

        try
        {
            var info = new ProcessStartInfo(command, arguments)
            {
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true,
            };

            using var process = Process.Start(info);
            if (process is null) return false;

            output = process.StandardOutput.ReadToEnd() + process.StandardError.ReadToEnd();
            process.WaitForExit(20000);
            return true;
        }
        catch
        {
            return false;
        }
    }

    private static string FirstLine(string text, string with)
    {
        foreach (string line in text.Split('\n'))
        {
            if (line.Contains(with, StringComparison.OrdinalIgnoreCase)) return line.Trim();
        }

        return "no aparece";
    }

    // ------------------------------------------------------------ archivo de Lightroom

    private static void ReadLightroomSample(string work)
    {
        string photo = Path.Combine(work, "desde-lightroom.CR2");
        string sample = LightroomSample.Replace("{BOM}", "\uFEFF", StringComparison.Ordinal);
        File.WriteAllText(XmpSidecar.PathFor(photo), sample);

        var marks = XmpSidecar.Read(photo);
        Check("Lightroom: marcas",
            marks is not null && marks.Rating == 3 && marks.Color == "red" && Same(marks.Keywords, new[] { "retrato", "estudio" }),
            marks is null ? "no se pudo leer" :
                $"{marks.Rating} estrellas, «{marks.Color}», {marks.Keywords.Count} palabras");

        var develop = XmpSidecar.ReadDevelop(photo);
        Check("Lightroom: ajustes",
            develop is not null &&
            Near(develop.Exposure, -1.25) &&
            Near(develop.Temperature, 4800) &&
            Near(develop.Tint, -10) &&
            Near(develop.Saturation, 5),
            develop is null ? "no se pudo leer" : Describe(develop));

        Check("Lightroom: curva de 4 puntos",
            develop is not null && develop.EffectiveCurve.Count == 4 &&
            Near(develop.EffectiveCurve[1].Y, 24) &&
            Near(develop.EffectiveCurve[2].Y, 210),
            develop is null ? "no se pudo leer" : Points(develop.EffectiveCurve));
    }

    // ------------------------------------------------------------ casos raros

    private static void EdgeCases(string work, string photo, XmpMarks marks, DevelopSettings develop)
    {
        string path = XmpSidecar.PathFor(photo);

        // Solo marcas.
        File.Delete(path);
        XmpSidecar.Write(photo, marks: new XmpMarks(2, "", Array.Empty<string>()));
        Check("solo marcas: sin ajustes", XmpSidecar.ReadDevelop(photo) is null, "sin crs:*");

        // Solo ajustes.
        File.Delete(path);
        XmpSidecar.Write(photo, develop: new DevelopSettings { Exposure = 0.5 });
        var alone = XmpSidecar.Read(photo);
        Check("solo ajustes: marcas vacías",
            alone is not null && alone.Rating == 0 && alone.Color == "" && alone.Keywords.Count == 0 &&
            XmpSidecar.ReadDevelop(photo) is not null,
            alone is null ? "no se pudo leer" : $"{alone.Rating} estrellas, {alone.Keywords.Count} palabras");

        // Marcar no borra los ajustes.
        File.Delete(path);
        XmpSidecar.Write(photo, marks, develop);
        XmpSidecar.Write(photo, marks: new XmpMarks(5, "green", new[] { "nueva" }));
        var kept = XmpSidecar.ReadDevelop(photo);
        Check("marcar conserva los ajustes",
            kept is not null && Near(kept.Exposure, develop.Exposure) && kept.EffectiveCurve.Count == develop.Curve.Count,
            kept is null ? "se perdieron" : Describe(kept));

        // Ajustar no borra las marcas.
        XmpSidecar.Write(photo, develop: new DevelopSettings { Exposure = 1.0 });
        var keptMarks = XmpSidecar.Read(photo);
        Check("ajustar conserva las marcas",
            keptMarks is not null && keptMarks.Rating == 5 && keptMarks.Color == "green" &&
            Same(keptMarks.Keywords, new[] { "nueva" }),
            keptMarks is null ? "se perdieron" : $"{keptMarks.Rating} estrellas, «{keptMarks.Color}»");

        // El rango de estrellas se recorta.
        XmpSidecar.Write(photo, marks: new XmpMarks(9, "", Array.Empty<string>()));
        var clamped = XmpSidecar.Read(photo);
        Check("estrellas fuera de rango se recortan", clamped?.Rating == 5, $"{clamped?.Rating.ToString() ?? "-"}");

        // Curva recta: no se escribe.
        XmpSidecar.Write(photo, develop: new DevelopSettings { Curve = DevelopSettings.Straight });
        Check("curva recta: sin ToneCurvePV2012",
            !File.ReadAllText(path).Contains("ToneCurvePV2012", StringComparison.Ordinal), "no está");

        // Sin palabras clave: no hay dc:subject.
        XmpSidecar.Write(photo, marks: new XmpMarks(1, "", Array.Empty<string>()));
        Check("sin palabras clave: sin dc:subject",
            !File.ReadAllText(path).Contains("dc:subject", StringComparison.Ordinal), "no está");

        // Foto sin .xmp.
        string bare = Path.Combine(work, "sin-sidecar.CR2");
        Check("foto sin .xmp: null",
            XmpSidecar.Read(bare) is null && XmpSidecar.ReadDevelop(bare) is null, "sin archivo");

        // .xmp roto: no revienta y se puede reescribir.
        string broken = Path.Combine(work, "roto.CR2");
        File.WriteAllText(XmpSidecar.PathFor(broken), "esto no es XML <<<");
        bool survived = XmpSidecar.Read(broken) is null && XmpSidecar.ReadDevelop(broken) is null;
        bool recovered = XmpSidecar.Write(broken, marks: new XmpMarks(2, "red", new[] { "ok" }));
        Check(".xmp roto: no revienta y se repone",
            survived && recovered && XmpSidecar.Read(broken)?.Rating == 2,
            survived ? "se reescribió" : "devolvió datos");
    }

    /// <summary>
    /// Un .xmp escrito por otra app debe conservar sus campos al reescribirlo:
    /// solo cambian los que LightSeeAI entiende.
    /// </summary>
    private static void KeepForeignFields(string work)
    {
        string photo = Path.Combine(work, "ajena.CR2");
        string sidecar = XmpSidecar.PathFor(photo);
        File.WriteAllText(sidecar, LightroomSample.Replace("{BOM}", "\uFEFF", StringComparison.Ordinal));

        bool written = XmpSidecar.Write(photo,
            new XmpMarks(5, "blue", new[] { "nueva" }),
            new DevelopSettings { Exposure = 0.5, Temperature = 6000 });

        var document = XDocument.Load(sidecar);
        var description = document.Descendants(Rdf + "Description").FirstOrDefault();
        string text = File.ReadAllText(sidecar);
        var marks = XmpSidecar.Read(photo);
        var develop = XmpSidecar.ReadDevelop(photo);

        Check("otra app: se reescribe", written, sidecar);

        Check("otra app: conserva xmp:CreatorTool",
            (string?)description?.Attribute(Xmp + "CreatorTool") == "Adobe Photoshop Lightroom Classic 13.2",
            (string?)description?.Attribute(Xmp + "CreatorTool") ?? "falta");

        Check("otra app: conserva crs:WhiteBalance",
            (string?)description?.Attribute(Crs + "WhiteBalance") == "Custom",
            (string?)description?.Attribute(Crs + "WhiteBalance") ?? "falta");

        Check("otra app: conserva photoshop:DateCreated",
            (string?)description?.Attribute(Photoshop + "DateCreated") is not null,
            (string?)description?.Attribute(Photoshop + "DateCreated") ?? "falta");

        Check("otra app: cambian marcas y ajustes",
            marks?.Rating == 5 && develop is not null && Near(develop.Exposure, 0.5),
            marks is null ? "sin marcas" : $"{marks.Rating} estrellas, exp {develop?.Exposure:0.00}");

        int headers = text.Split("<?xpacket begin=", StringSplitOptions.None).Length - 1;
        Check("otra app: una sola cabecera xpacket", headers == 1, $"{headers} cabecera(s)");
    }

    // ------------------------------------------------------------ ayudas

    private static bool Near(double a, double b) => Math.Abs(a - b) < 0.0001;

    private static bool Same(IReadOnlyList<string> a, IReadOnlyList<string> b) =>
        a.Count == b.Count && a.All(name => b.Any(other => string.Equals(name, other, StringComparison.OrdinalIgnoreCase)));

    private static string Describe(DevelopSettings develop) =>
        string.Create(CultureInfo.InvariantCulture,
            $"exp {develop.Exposure:0.00}, temp {develop.Temperature:0}, tinte {develop.Tint:0}, sat {develop.Saturation:0}");

    private static string Points(IReadOnlyList<CurvePoint> points) =>
        string.Join(" | ", points.Select(p => string.Create(CultureInfo.InvariantCulture, $"{p.X:0},{p.Y:0}")));

    private static void Check(string name, bool ok, string detail)
    {
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(40) + detail);
        if (!ok) _failures++;
    }

    private static void Info(string text)
    {
        Log.AppendLine("AVISO " + text);
        _warnings++;
    }

    private static void DeleteFolder(string path)
    {
        try
        {
            if (Directory.Exists(path)) Directory.Delete(path, recursive: true);
        }
        catch
        {
            // Si queda la carpeta, la prueba igual informa el resultado.
        }
    }
}
