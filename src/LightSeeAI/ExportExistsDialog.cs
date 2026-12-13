// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace LightSeeAI;

public enum ExportExistsChoice
{
    Cancel,
    KeepBoth,
    Replace,
}

/// <summary>
/// Aviso de exportación cuando el archivo ya existe. Los botones dicen qué hacen
/// y se ve el nombre nuevo propuesto.
/// </summary>
internal sealed class ExportExistsDialog : Window
{
    private ExportExistsDialog(string existingName, string newName)
    {
        Title = L.Get("ExportExistsTitle");
        Width = 400;
        SizeToContent = SizeToContent.Height;
        WindowStartupLocation = WindowStartupLocation.CenterOwner;
        ResizeMode = ResizeMode.NoResize;
        ShowInTaskbar = false;
        Background = Brush("Canvas", Color.FromRgb(0x12, 0x14, 0x17));
        Foreground = Brush("Text", Colors.White);

        var title = new TextBlock
        {
            Text = L.Format("Msg_ExportExistsOne", existingName),
            FontSize = 13,
            TextWrapping = TextWrapping.Wrap,
        };

        var hint = new TextBlock
        {
            Text = L.Get("ExportKeepBothHint"),
            Margin = new Thickness(0, 12, 0, 3),
            Opacity = 0.7,
            FontSize = 11,
        };

        var proposed = new TextBlock
        {
            Text = newName,
            FontWeight = FontWeights.SemiBold,
            Foreground = Brush("Accent", Color.FromRgb(0x5B, 0x9D, 0xFF)),
            TextWrapping = TextWrapping.Wrap,
        };

        var replaceHint = new TextBlock
        {
            Text = L.Get("ExportReplaceHint"),
            Margin = new Thickness(0, 10, 0, 14),
            Opacity = 0.7,
            FontSize = 11,
            TextWrapping = TextWrapping.Wrap,
        };

        var keep = new Button
        {
            Content = L.Get("ExportKeepBoth"),
            IsDefault = true,
            MinWidth = 108,
            Margin = new Thickness(0, 0, 6, 0),
            Background = Brush("Accent", Color.FromRgb(0x5B, 0x9D, 0xFF)),
            BorderBrush = Brush("Accent", Color.FromRgb(0x5B, 0x9D, 0xFF)),
            Foreground = Brushes.White,
        };

        var replace = new Button
        {
            Content = L.Get("ExportReplace"),
            MinWidth = 96,
            Margin = new Thickness(0, 0, 6, 0),
        };

        var cancel = new Button
        {
            Content = L.Get("Cancel"),
            IsCancel = true,
            MinWidth = 90,
        };

        keep.Click += (_, _) => Close(ExportExistsChoice.KeepBoth);
        replace.Click += (_, _) => Close(ExportExistsChoice.Replace);

        var buttons = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right };
        buttons.Children.Add(keep);
        buttons.Children.Add(replace);
        buttons.Children.Add(cancel);

        var panel = new StackPanel { Margin = new Thickness(18, 16, 18, 16) };
        panel.Children.Add(title);
        panel.Children.Add(hint);
        panel.Children.Add(proposed);
        panel.Children.Add(replaceHint);
        panel.Children.Add(buttons);

        Content = new Border
        {
            BorderBrush = Brush("Line", Color.FromRgb(0x2E, 0x34, 0x3B)),
            BorderThickness = new Thickness(1),
            Background = Brush("Chrome", Color.FromRgb(0x1C, 0x1F, 0x23)),
            Child = panel,
        };
    }

    /// <summary>Para dibujar el diálogo en las pruebas.</summary>
    internal static ExportExistsDialog CreateForTest(string existingName, string newName)
        => new(existingName, newName);

    public ExportExistsChoice Choice { get; private set; } = ExportExistsChoice.Cancel;

    /// <summary>Pregunta qué hacer y devuelve la elección. Cancelar no toca nada.</summary>
    public static ExportExistsChoice Ask(Window owner, string existingName, string newName)
    {
        var dialog = new ExportExistsDialog(existingName, newName) { Owner = owner };
        dialog.ShowDialog();
        return dialog.Choice;
    }

    private void Close(ExportExistsChoice choice)
    {
        Choice = choice;
        DialogResult = choice != ExportExistsChoice.Cancel;
        Close();
    }

    private static Brush Brush(string key, Color fallback)
        => Application.Current?.TryFindResource(key) as Brush ?? new SolidColorBrush(fallback);
}
