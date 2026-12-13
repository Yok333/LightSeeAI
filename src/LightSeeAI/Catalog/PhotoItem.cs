// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.ComponentModel;
using System.IO;
using System.Runtime.CompilerServices;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace LightSeeAI.Catalog;

public enum ThumbState
{
    Pending,
    Ready,
    Failed,
}

/// <summary>
/// Una foto en la vista de contactos. La miniatura no se guarda: se lee de la caché
/// de disco cuando la fila entra en pantalla y se suelta cuando sale.
/// </summary>
public sealed class PhotoItem : INotifyPropertyChanged
{
    private BitmapSource? _thumb;
    private PhotoMetadata _metadata = PhotoMetadata.Empty;
    private ThumbState _state = ThumbState.Pending;
    private bool _isSelected;
    private bool _loading;
    private int _rating;
    private string _color = ColorLabels.None;
    private Brush _colorBrush = ColorLabels.BrushFor(ColorLabels.None);
    private IReadOnlyList<string> _keywords = Array.Empty<string>();

    public PhotoItem(string path)
    {
        Path = path;
        FileName = System.IO.Path.GetFileName(path);
    }

    public string Path { get; }

    public string FileName { get; }

    /// <summary>Posición en la lista; la usa la cuadrícula para saber qué es visible.</summary>
    public int Index { get; set; }

    public BitmapSource? Thumb
    {
        get => _thumb;
        private set
        {
            if (ReferenceEquals(_thumb, value)) return;
            _thumb = value;
            Raise();
            Raise(nameof(Placeholder));
        }
    }

    public PhotoMetadata Metadata
    {
        get => _metadata;
        set
        {
            _metadata = value;
            Raise();
            Raise(nameof(Detail));
            Raise(nameof(Placeholder));
        }
    }

    public ThumbState State
    {
        get => _state;
        set
        {
            if (_state == value) return;
            _state = value;
            Raise();
            Raise(nameof(Placeholder));
        }
    }

    public bool IsSelected
    {
        get => _isSelected;
        set
        {
            if (_isSelected == value) return;
            _isSelected = value;
            Raise();
        }
    }

    /// <summary>
    /// Carga la miniatura desde la caché de disco. Devuelve false si todavía no está
    /// en la caché o si el archivo no tiene miniatura.
    /// </summary>
    public bool LoadThumb()
    {
        if (_thumb is not null) return true;
        if (_loading) return false;

        _loading = true;
        try
        {
            if (!ThumbnailCache.TryLoad(Path, out var bitmap) || bitmap is null) return false;

            Thumb = bitmap;
            return true;
        }
        finally
        {
            _loading = false;
        }
    }

    /// <summary>Suelta la imagen para que el recolector la libere.</summary>
    public void ReleaseThumb() => Thumb = null;

    /// <summary>Estrellas de 0 a 5.</summary>
    public int Rating
    {
        get => _rating;
        set
        {
            int rating = Math.Clamp(value, 0, 5);
            if (_rating == rating) return;
            _rating = rating;
            Raise();
            Raise(nameof(Stars));
        }
    }

    /// <summary>Cinco símbolos: llenos y vacíos.</summary>
    public string Stars => new string('★', _rating) + new string('☆', 5 - _rating);

    /// <summary>Color de etiqueta; vacío es sin color.</summary>
    public string Color
    {
        get => _color;
        set
        {
            if (_color == value) return;
            _color = value;
            _colorBrush = ColorLabels.BrushFor(value);
            Raise();
            Raise(nameof(ColorBrush));
        }
    }

    public Brush ColorBrush => _colorBrush;

    public IReadOnlyList<string> Keywords
    {
        get => _keywords;
        set
        {
            _keywords = value;
            Raise();
            Raise(nameof(KeywordsText));
        }
    }

    public string KeywordsText => string.Join(", ", _keywords);

    /// <summary>Texto que se ve mientras no hay miniatura.</summary>
    public string Placeholder => _thumb is not null
        ? ""
        : _state == ThumbState.Failed ? "sin vista previa" : "…";

    /// <summary>Segunda línea de la tarjeta.</summary>
    public string Detail
    {
        get
        {
            var parts = new List<string>(3);
            if (_metadata.Taken != "—") parts.Add(_metadata.Taken);
            else if (_metadata.Iso != "—") parts.Add("ISO " + _metadata.Iso);
            if (_metadata.Size != "—") parts.Add(_metadata.Size);
            return string.Join("  ·  ", parts);
        }
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    private void Raise([CallerMemberName] string? name = null)
        => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
}

/// <summary>
/// Una fila de la cuadrícula. Guarda solo su posición: las fichas se arman cuando
/// la fila entra en pantalla y se sueltan cuando sale. Así la memoria no depende
/// del total de fotos.
/// </summary>
public sealed class PhotoRow : INotifyPropertyChanged
{
    private IReadOnlyList<PhotoItem> _items = Array.Empty<PhotoItem>();

    public PhotoRow(int start, int count)
    {
        Start = start;
        Count = count;
    }

    /// <summary>Posición de la primera foto de la fila en la lista visible.</summary>
    public int Start { get; }

    public int Count { get; }

    /// <summary>Arma las fichas de esta fila cuando la cuadrícula las pide.</summary>
    public Func<PhotoRow, IReadOnlyList<PhotoItem>>? Loader { get; set; }

    public bool Loaded => _items.Count > 0;

    public IReadOnlyList<PhotoItem> Items
    {
        get
        {
            if (_items.Count == 0 && Loader is { } loader) _items = loader(this);
            return _items;
        }
    }

    public void Attach(IReadOnlyList<PhotoItem> items)
    {
        if (items.Count == 0) return;

        _items = items;
        Raise();
    }

    public void Detach()
    {
        if (_items.Count == 0) return;

        _items = Array.Empty<PhotoItem>();
        Raise();
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    private void Raise() => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nameof(Items)));
}
