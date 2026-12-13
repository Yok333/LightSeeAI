// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

namespace LightSeeAI.Imaging;

/// <summary>Un punto de la curva, en coordenadas 0 a 255.</summary>
public readonly record struct CurvePoint(double X, double Y);

/// <summary>Ajustes del revelado. No tocan el original: van en el catálogo y en el .xmp.</summary>
public sealed record DevelopSettings
{
    public double Exposure { get; init; }

    public double Temperature { get; init; } = 6500;

    public double Tint { get; init; }

    public double Saturation { get; init; }

    public IReadOnlyList<CurvePoint> Curve { get; init; } = Array.Empty<CurvePoint>();

    public static DevelopSettings Default { get; } = new();

    /// <summary>Curva recta, la que no cambia nada.</summary>
    public static IReadOnlyList<CurvePoint> Straight { get; } =
        new[] { new CurvePoint(0, 0), new CurvePoint(255, 255) };

    public IReadOnlyList<CurvePoint> EffectiveCurve => Curve.Count >= 2 ? Curve : Straight;

    /// <summary>Sin ningún ajuste: es la foto tal cual.</summary>
    public bool IsNeutral =>
        Exposure == 0 && Temperature == 6500 && Tint == 0 && Saturation == 0 &&
        IsStraight(EffectiveCurve);

    public static bool IsStraight(IReadOnlyList<CurvePoint> curve)
        => curve.Count == 2 &&
           curve[0] == new CurvePoint(0, 0) &&
           curve[1] == new CurvePoint(255, 255);

    /// <summary>Ordena, recorta y deja los extremos en 0 y 255.</summary>
    public static IReadOnlyList<CurvePoint> Sanitize(IEnumerable<CurvePoint> points)
    {
        var list = points
            .Select(p => new CurvePoint(
                Math.Clamp(p.X, 0, 255),
                Math.Clamp(p.Y, 0, 255)))
            .OrderBy(p => p.X)
            .ToList();

        if (list.Count < 2) return Straight;

        list[0] = list[0] with { X = 0 };
        list[^1] = list[^1] with { X = 255 };

        for (int i = 1; i < list.Count; i++)
        {
            double min = list[i - 1].X + 1;
            if (list[i].X < min) list[i] = list[i] with { X = Math.Min(min, 255) };
        }

        return list;
    }
}
