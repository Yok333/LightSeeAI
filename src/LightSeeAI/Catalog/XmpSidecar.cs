// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Globalization;
using System.IO;
using System.Text;
using System.Xml;
using System.Xml.Linq;
using LightSeeAI.Imaging;

namespace LightSeeAI.Catalog;

/// <summary>Marcas de una foto: estrellas, color y palabras clave.</summary>
public sealed record XmpMarks(int Rating, string Color, IReadOnlyList<string> Keywords);

/// <summary>
/// Archivo .xmp al lado de la foto. Guarda las marcas y los ajustes de revelado.
/// Es la red de seguridad si el catálogo falla, y lo leen otros programas.
/// </summary>
public static class XmpSidecar
{
    private const string XmpNs = "http://ns.adobe.com/xap/1.0/";
    private const string DcNs = "http://purl.org/dc/elements/1.1/";
    private const string RdfNs = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
    private const string MetaNs = "adobe:ns:meta/";
    private const string CrsNs = "http://ns.adobe.com/camera-raw-settings/1.0/";

    private static readonly XNamespace Xmp = XmpNs;
    private static readonly XNamespace Dc = DcNs;
    private static readonly XNamespace Rdf = RdfNs;
    private static readonly XNamespace Meta = MetaNs;
    private static readonly XNamespace Crs = CrsNs;

    /// <summary>Cabecera y pie del paquete XMP, como los escribe Adobe.</summary>
    private const string PacketHead = "<?xpacket begin=\"\uFEFF\" id=\"W5M0MpCehiHzreSzNTczkc9d\"?>\n";
    private const string PacketTail = "\n<?xpacket end=\"w\"?>";

    /// <summary>Ruta del .xmp: el nombre completo de la foto más «.xmp».</summary>
    public static string PathFor(string photoPath) => photoPath + ".xmp";

    /// <summary>
    /// Escribe el archivo al lado de la foto. Lo que no se pasa se conserva de lo
    /// que ya había: marcar una foto no borra sus ajustes, y al revés.
    /// Devuelve false si no se puede escribir.
    /// </summary>
    public static bool Write(string photoPath, XmpMarks? marks = null, DevelopSettings? develop = null)
    {
        string sidecar = PathFor(photoPath);
        string temp = sidecar + ".tmp";

        try
        {
            // Se parte del archivo que ya hay: lo que no entendemos no se toca.
            var document = LoadOrCreate(sidecar);
            var description = EnsureDescription(document);

            if (marks is not null) ApplyMarks(description, marks);
            if (develop is not null) ApplyDevelop(description, develop);

            // El paquete viejo puede traer sus propias instrucciones.
            foreach (var instruction in document.Nodes().OfType<XProcessingInstruction>().ToList())
            {
                if (instruction.Target == "xpacket") instruction.Remove();
            }

            // El paquete va sin declaración XML, y el comienzo lleva el BOM, como en Adobe.
            var settings = new XmlWriterSettings
            {
                Indent = true,
                OmitXmlDeclaration = true,
                Encoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false),
            };

            var body = new StringBuilder();
            using (var writer = XmlWriter.Create(body, settings)) document.Save(writer);

            // Primero a un temporal, después el reemplazo: nunca queda un .xmp a medias.
            File.WriteAllText(temp, PacketHead + body + PacketTail,
                new UTF8Encoding(encoderShouldEmitUTF8Identifier: false));
            File.Move(temp, sidecar, overwrite: true);
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or XmlException)
        {
            TryDelete(temp);
            return false;
        }
    }

    /// <summary>El documento que ya existe, o uno nuevo si falta o está roto.</summary>
    private static XDocument LoadOrCreate(string sidecar)
    {
        try
        {
            if (File.Exists(sidecar))
            {
                var loaded = XDocument.Load(sidecar, LoadOptions.None);
                if (loaded.Root?.Name == Meta + "xmpmeta") return loaded;
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or XmlException)
        {
            // Un archivo roto se reemplaza por uno nuevo.
        }

        return new XDocument(
            new XElement(Meta + "xmpmeta",
                new XAttribute(XNamespace.Xmlns + "x", MetaNs),
                new XAttribute(Meta + "xmptk", "LightSeeAI"),
                new XElement(Rdf + "RDF",
                    new XAttribute(XNamespace.Xmlns + "rdf", RdfNs))));
    }

    /// <summary>La primera descripción RDF; se crea si el archivo no tiene ninguna.</summary>
    private static XElement EnsureDescription(XDocument document)
    {
        var description = document.Root?.Descendants(Rdf + "Description").FirstOrDefault();
        if (description is not null) return description;

        var rdf = document.Root?.Element(Rdf + "RDF");
        if (rdf is null)
        {
            rdf = new XElement(Rdf + "RDF", new XAttribute(XNamespace.Xmlns + "rdf", RdfNs));
            document.Root?.Add(rdf);
        }

        description = new XElement(Rdf + "Description",
            new XAttribute(XNamespace.Xmlns + "xmp", XmpNs),
            new XAttribute(XNamespace.Xmlns + "dc", DcNs),
            new XAttribute(Rdf + "about", ""));

        rdf.Add(description);
        return description;
    }

    /// <summary>Agrega el prefijo si falta, para que el campo salga con su nombre de Adobe.</summary>
    private static void EnsurePrefix(XElement element, string prefix, XNamespace ns)
    {
        if (element.Attribute(XNamespace.Xmlns + prefix) is null)
        {
            element.Add(new XAttribute(XNamespace.Xmlns + prefix, ns.NamespaceName));
        }
    }

    /// <summary>Cambia solo las marcas; los demás campos quedan como estaban.</summary>
    private static void ApplyMarks(XElement description, XmpMarks marks)
    {
        EnsurePrefix(description, "xmp", Xmp);
        description.SetAttributeValue(Xmp + "Rating", Math.Clamp(marks.Rating, 0, 5));

        if (LabelOf(marks.Color) is { Length: > 0 } label)
        {
            description.SetAttributeValue(Xmp + "Label", label);
        }
        else
        {
            description.Attribute(Xmp + "Label")?.Remove();
        }

        var subject = description.Element(Dc + "subject");

        if (marks.Keywords.Count == 0)
        {
            subject?.Remove();
            return;
        }

        EnsurePrefix(description, "dc", Dc);

        if (subject is null)
        {
            subject = new XElement(Dc + "subject");
            description.Add(subject);
        }

        subject.ReplaceNodes(new XElement(Rdf + "Bag",
            marks.Keywords.Select(name => new XElement(Rdf + "li", name))));
    }

    /// <summary>Cambia solo los ajustes de revelado; los demás campos quedan como estaban.</summary>
    private static void ApplyDevelop(XElement description, DevelopSettings develop)
    {
        EnsurePrefix(description, "crs", Crs);

        description.SetAttributeValue(Crs + "Exposure2012", Format(develop.Exposure, "0.00"));
        description.SetAttributeValue(Crs + "Temperature", Format(develop.Temperature, "0"));
        description.SetAttributeValue(Crs + "Tint", Format(develop.Tint, "0"));
        description.SetAttributeValue(Crs + "Saturation", Format(develop.Saturation, "0"));

        var curve = description.Element(Crs + "ToneCurvePV2012");

        if (DevelopSettings.IsStraight(develop.EffectiveCurve))
        {
            curve?.Remove();
            return;
        }

        if (curve is null)
        {
            curve = new XElement(Crs + "ToneCurvePV2012");
            description.Add(curve);
        }

        curve.ReplaceNodes(new XElement(Rdf + "Seq",
            develop.EffectiveCurve.Select(point => new XElement(Rdf + "li",
                Format(point.X, "0") + ", " + Format(point.Y, "0")))));
    }

    /// <summary>Lee el .xmp de una foto; null si no existe o no se puede leer.</summary>
    public static XmpMarks? Read(string photoPath) => ReadAll(photoPath)?.Marks;

    /// <summary>Ajustes de revelado guardados; null si el archivo no los tiene.</summary>
    public static DevelopSettings? ReadDevelop(string photoPath) => ReadAll(photoPath)?.Develop;

    private static (XmpMarks Marks, DevelopSettings? Develop)? ReadAll(string photoPath)
    {
        string sidecar = PathFor(photoPath);
        if (!File.Exists(sidecar)) return null;

        try
        {
            var document = XDocument.Load(sidecar, LoadOptions.None);
            var description = document.Root?.Descendants(Rdf + "Description").FirstOrDefault();
            if (description is null) return null;

            int rating = 0;
            if (int.TryParse((string?)description.Attribute(Xmp + "Rating"),
                    NumberStyles.Integer, CultureInfo.InvariantCulture, out int value))
            {
                rating = Math.Clamp(value, 0, 5);
            }

            var keywords = document.Root?
                .Descendants(Dc + "subject")
                .Elements(Rdf + "Bag")
                .Elements(Rdf + "li")
                .Select(item => item.Value.Trim())
                .Where(name => name.Length > 0)
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToList() ?? new List<string>();

            var marks = new XmpMarks(rating, ColorOf((string?)description.Attribute(Xmp + "Label")), keywords);

            bool hasDevelop =
                description.Attribute(Crs + "Exposure2012") is not null ||
                description.Attribute(Crs + "Temperature") is not null ||
                description.Attribute(Crs + "Tint") is not null ||
                description.Attribute(Crs + "Saturation") is not null ||
                description.Element(Crs + "ToneCurvePV2012") is not null;

            DevelopSettings? develop = null;

            if (hasDevelop)
            {
                develop = new DevelopSettings
                {
                    Exposure = Number(description, "Exposure2012", 0),
                    Temperature = Number(description, "Temperature", 6500),
                    Tint = Number(description, "Tint", 0),
                    Saturation = Number(description, "Saturation", 0),
                    Curve = ReadCurve(description),
                };
            }

            return (marks, develop);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or XmlException)
        {
            return null;
        }
    }

    private static IReadOnlyList<CurvePoint> ReadCurve(XElement description)
    {
        var points = description
            .Element(Crs + "ToneCurvePV2012")?
            .Elements(Rdf + "Seq")
            .Elements(Rdf + "li")
            .Select(item => item.Value.Split(','))
            .Where(parts => parts.Length == 2)
            .Select(parts => new CurvePoint(
                Parse(parts[0]), Parse(parts[1])))
            .ToList();

        return points is { Count: >= 2 } ? DevelopSettings.Sanitize(points) : Array.Empty<CurvePoint>();
    }

    private static double Number(XElement description, string name, double fallback)
    {
        string? text = (string?)description.Attribute(Crs + name);

        return double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out double value)
            ? value
            : fallback;
    }

    private static double Parse(string text)
        => double.TryParse(text.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out double value)
            ? Math.Clamp(value, 0, 255)
            : 0;

    private static string Format(double value, string format)
        => Math.Round(value, 4).ToString(format, CultureInfo.InvariantCulture);

    /// <summary>Nombre del color en el archivo; vacío es sin color.</summary>
    private static string LabelOf(string color) => color switch
    {
        "red" => "Red",
        "yellow" => "Yellow",
        "green" => "Green",
        "blue" => "Blue",
        "purple" => "Purple",
        _ => "",
    };

    /// <summary>Color a partir del nombre del archivo; acepta el nombre en español.</summary>
    private static string ColorOf(string? label) => (label ?? "").Trim().ToLowerInvariant() switch
    {
        "red" or "rojo" => "red",
        "yellow" or "amarillo" => "yellow",
        "green" or "verde" => "green",
        "blue" or "azul" => "blue",
        "purple" or "violeta" => "purple",
        _ => "",
    };

    private static void TryDelete(string path)
    {
        try
        {
            if (File.Exists(path)) File.Delete(path);
        }
        catch
        {
            // Un temporal que no se puede borrar no cambia el resultado.
        }
    }
}
