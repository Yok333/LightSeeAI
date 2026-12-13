// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace LightSeeAI;

/// <summary>Pide el nombre base y el número inicial para renombrar en lote.</summary>
internal sealed class RenameDialog : Window
{
    private readonly TextBox _prefix;
    private readonly TextBox _start;
    private readonly TextBlock _preview;
    private readonly int _count;
    private readonly string _sampleName;

    public RenameDialog(int count, string sampleName)
    {
        _count = count;
        _sampleName = sampleName;

        Title = count == 1 ? L.Get("RenameTitleOne") : L.Format("RenameTitleMany", count);
        Width = 380;
        SizeToContent = SizeToContent.Height;
        WindowStartupLocation = WindowStartupLocation.CenterOwner;
        ResizeMode = ResizeMode.NoResize;
        ShowInTaskbar = false;
        Background = new SolidColorBrush(Color.FromRgb(0x1E, 0x1E, 0x1E));
        Foreground = Brushes.White;

        _prefix = new TextBox
        {
            Text = Path.GetFileNameWithoutExtension(sampleName),
            Margin = new Thickness(0, 2, 0, 8),
        };

        _start = new TextBox
        {
            Text = "1",
            Width = 70,
            HorizontalAlignment = HorizontalAlignment.Left,
            Margin = new Thickness(0, 2, 0, 8),
        };

        _preview = new TextBlock
        {
            TextWrapping = TextWrapping.Wrap,
            Opacity = 0.75,
            Margin = new Thickness(0, 4, 0, 10),
        };

        var ok = new Button
        {
            Content = L.Get("Rename").TrimEnd('…'),
            IsDefault = true,
            MinWidth = 90,
            Margin = new Thickness(0, 0, 6, 0),
        };

        var cancel = new Button { Content = L.Get("Cancel"), IsCancel = true, MinWidth = 90 };

        ok.Click += (_, _) =>
        {
            if (Prefix.Length > 0) DialogResult = true;
        };

        _prefix.TextChanged += (_, _) => UpdatePreview();
        _start.TextChanged += (_, _) => UpdatePreview();

        var buttons = new StackPanel
        {
            Orientation = Orientation.Horizontal,
            HorizontalAlignment = HorizontalAlignment.Right,
        };

        buttons.Children.Add(ok);
        buttons.Children.Add(cancel);

        var panel = new StackPanel { Margin = new Thickness(14) };
        panel.Children.Add(new TextBlock { Text = L.Get("BaseName") });
        panel.Children.Add(_prefix);
        panel.Children.Add(new TextBlock { Text = L.Get("StartNumber") });
        panel.Children.Add(_start);
        panel.Children.Add(_preview);
        panel.Children.Add(buttons);

        Content = panel;
        UpdatePreview();
    }

    /// <summary>Nombre sin número ni extensión.</summary>
    public string Prefix => _prefix.Text.Trim();

    /// <summary>Primer número; nunca menor que 1.</summary>
    public int Start => int.TryParse(_start.Text, out int value) ? Math.Max(1, value) : 1;

    /// <summary>Ancho del número. Es el mismo que usa el plan de renombrado.</summary>
    internal static string Digits(int start, int count)
        => new('0', Math.Max(3, (start + count - 1).ToString().Length));

    private void UpdatePreview()
    {
        string extension = Path.GetExtension(_sampleName);
        string digits = Digits(Start, _count);
        string first = Prefix + "_" + Start.ToString(digits) + extension;
        string last = Prefix + "_" + (Start + _count - 1).ToString(digits) + extension;

        _preview.Text = _count == 1
            ? L.Format("PreviewOne", first)
            : L.Format("PreviewMany", first, last);
    }
}
