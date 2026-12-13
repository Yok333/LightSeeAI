// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Windows.Media;

namespace LightSeeAI.Catalog;

public sealed record ColorLabel(string Key, string Name, Brush Brush);

/// <summary>Los colores de etiqueta, en el orden en que se recorren al hacer clic.</summary>
public static class ColorLabels
{
    public const string None = "";

    public static readonly IReadOnlyList<ColorLabel> All = new[]
    {
        new ColorLabel("red", "Rojo", Frozen(214, 64, 69)),
        new ColorLabel("yellow", "Amarillo", Frozen(224, 179, 74)),
        new ColorLabel("green", "Verde", Frozen(90, 170, 100)),
        new ColorLabel("blue", "Azul", Frozen(74, 144, 226)),
        new ColorLabel("purple", "Violeta", Frozen(160, 110, 200)),
    };

    private static readonly Brush NoneBrush = Frozen(38, 38, 38);

    public static Brush BrushFor(string key)
    {
        foreach (var label in All)
        {
            if (label.Key == key) return label.Brush;
        }

        return NoneBrush;
    }

    /// <summary>Color siguiente al hacer clic; después del último vuelve a ninguno.</summary>
    public static string Next(string key)
    {
        for (int i = 0; i < All.Count; i++)
        {
            if (All[i].Key == key) return i + 1 < All.Count ? All[i + 1].Key : None;
        }

        return All[0].Key;
    }

    private static Brush Frozen(byte r, byte g, byte b)
    {
        var brush = new SolidColorBrush(Color.FromRgb(r, g, b));
        brush.Freeze();
        return brush;
    }
}
