// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.ComponentModel;
using System.Windows.Media.Imaging;

namespace LightSeeAI;

/// <summary>
/// Una foto del carrusel de abajo. Es liviana: solo la ruta, la miniatura de la
/// caché y si es la foto abierta. No toca la cuadrícula.
/// </summary>
public sealed class FilmstripItem : INotifyPropertyChanged
{
    private BitmapSource? _thumb;
    private bool _isCurrent;

    public FilmstripItem(string path)
    {
        Path = path;
        FileName = System.IO.Path.GetFileName(path);
    }

    public string Path { get; }

    public string FileName { get; }

    public BitmapSource? Thumb
    {
        get => _thumb;
        set
        {
            if (ReferenceEquals(_thumb, value)) return;
            _thumb = value;
            Raise(nameof(Thumb));
        }
    }

    /// <summary>La foto que se está viendo: se marca con el color de acento.</summary>
    public bool IsCurrent
    {
        get => _isCurrent;
        set
        {
            if (_isCurrent == value) return;
            _isCurrent = value;
            Raise(nameof(IsCurrent));
        }
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    private void Raise(string name) => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
}
