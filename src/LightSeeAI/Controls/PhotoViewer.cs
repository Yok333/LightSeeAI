// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace LightSeeAI.Controls;

/// <summary>
/// Visor con zoom en el cursor y arrastre. Un píxel de imagen = un píxel de pantalla
/// cuando el zoom está al 100 %.
/// </summary>
public sealed class PhotoViewer : FrameworkElement
{
    private BitmapSource? _source;
    private double _scale = 1;
    private double _offsetX;
    private double _offsetY;
    private bool _fitMode = true;
    private bool _dragging;
    private Point _lastDrag;

    private const double MinScale = 0.02;
    private const double MaxScale = 32.0;

    public event EventHandler? ViewChanged;

    public PhotoViewer()
    {
        ClipToBounds = true;
        Focusable = true;
        RenderOptions.SetBitmapScalingMode(this, BitmapScalingMode.HighQuality);
    }

    public BitmapSource? Source => _source;

    public double Scale => _scale;

    public double ZoomPercent => _scale * 100.0;

    // Para las pruebas sin pantalla: leer el estado y mover como lo hace el ratón.
    internal double OffsetX => _offsetX;

    internal double OffsetY => _offsetY;

    internal bool IsFitMode => _fitMode;

    /// <summary>Punto de la imagen que se ve en un punto de la ventana.</summary>
    internal Point ToImagePoint(Point screen) => new((screen.X - _offsetX) / _scale, (screen.Y - _offsetY) / _scale);

    /// <summary>Desplaza la foto, con el límite de no dejar huecos en los bordes.</summary>
    internal void PanBy(double dx, double dy)
    {
        if (_source is null) return;

        _offsetX += dx;
        _offsetY += dy;
        ClampOffsets();
        InvalidateVisual();
        ViewChanged?.Invoke(this, EventArgs.Empty);
    }

    public void SetImage(BitmapSource? source)
    {
        _source = source;
        if (source is null)
        {
            _scale = 1;
            _offsetX = _offsetY = 0;
        }
        else
        {
            FitToView();
        }

        InvalidateVisual();
        ViewChanged?.Invoke(this, EventArgs.Empty);
    }

    /// <summary>
    /// Cambia la imagen por otra del mismo contenido (por ejemplo, la vista previa
    /// revelada) sin mover el zoom. Ajusta la escala si cambia el tamaño en píxeles.
    /// </summary>
    public void ReplaceImage(BitmapSource? source)
    {
        int oldWidth = _source?.PixelWidth ?? 0;
        _source = source;

        if (source is not null && oldWidth > 0 && source.PixelWidth > 0)
        {
            double scale = oldWidth / (double)source.PixelWidth;
            _scale *= scale;
            _offsetX *= scale;
            _offsetY *= scale;
            ClampOffsets();
        }

        InvalidateVisual();
        ViewChanged?.Invoke(this, EventArgs.Empty);
    }

    public void FitToView()
    {
        _fitMode = true;
        ApplyFit();
        InvalidateVisual();
        ViewChanged?.Invoke(this, EventArgs.Empty);
    }

    /// <summary>Zoom 1:1 real en el monitor actual (un píxel de imagen en un píxel físico).</summary>
    public void ActualSize()
    {
        if (_source is null) return;

        _fitMode = false;
        var dpi = VisualTreeHelper.GetDpi(this);
        double dpiScale = dpi.DpiScaleX <= 0 ? 1.0 : dpi.DpiScaleX;

        var center = new Point(ActualWidth / 2, ActualHeight / 2);
        SetScale(1.0 / dpiScale, center);
    }

    public void ZoomBy(double factor, Point? anchor = null)
    {
        if (_source is null) return;
        _fitMode = false;
        SetScale(_scale * factor, anchor ?? new Point(ActualWidth / 2, ActualHeight / 2));
    }

    private void SetScale(double target, Point anchor)
    {
        if (_source is null) return;

        double newScale = Math.Clamp(target, MinScale, MaxScale);
        if (Math.Abs(newScale - _scale) < 1e-9)
        {
            return;
        }

        double imageX = (anchor.X - _offsetX) / _scale;
        double imageY = (anchor.Y - _offsetY) / _scale;

        _scale = newScale;
        _offsetX = anchor.X - imageX * _scale;
        _offsetY = anchor.Y - imageY * _scale;

        ClampOffsets();
        InvalidateVisual();
        ViewChanged?.Invoke(this, EventArgs.Empty);
    }

    private void ApplyFit()
    {
        if (_source is null || ActualWidth <= 0 || ActualHeight <= 0)
        {
            return;
        }

        double sx = ActualWidth / _source.PixelWidth;
        double sy = ActualHeight / _source.PixelHeight;
        _scale = Math.Clamp(Math.Min(sx, sy) * 0.98, MinScale, MaxScale);

        _offsetX = (ActualWidth - _source.PixelWidth * _scale) / 2;
        _offsetY = (ActualHeight - _source.PixelHeight * _scale) / 2;
    }

    private void ClampOffsets()
    {
        if (_source is null) return;

        double w = _source.PixelWidth * _scale;
        double h = _source.PixelHeight * _scale;

        if (w <= ActualWidth)
        {
            _offsetX = (ActualWidth - w) / 2;
        }
        else
        {
            _offsetX = Math.Clamp(_offsetX, ActualWidth - w, 0);
        }

        if (h <= ActualHeight)
        {
            _offsetY = (ActualHeight - h) / 2;
        }
        else
        {
            _offsetY = Math.Clamp(_offsetY, ActualHeight - h, 0);
        }
    }

    protected override void OnRenderSizeChanged(SizeChangedInfo sizeInfo)
    {
        base.OnRenderSizeChanged(sizeInfo);
        if (_fitMode)
        {
            ApplyFit();
            ViewChanged?.Invoke(this, EventArgs.Empty);
        }
        else
        {
            ClampOffsets();
        }

        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc)
    {
        var background = new SolidColorBrush(Color.FromRgb(27, 27, 27));
        background.Freeze();
        dc.DrawRectangle(background, null, new Rect(RenderSize));

        if (_source is null)
        {
            DrawEmptyState(dc);
            return;
        }

        var dest = new Rect(_offsetX, _offsetY,
            _source.PixelWidth * _scale, _source.PixelHeight * _scale);
        dc.DrawImage(_source, dest);
    }

    private void DrawEmptyState(DrawingContext dc)
    {
        var brush = new SolidColorBrush(Color.FromRgb(150, 150, 150));
        brush.Freeze();

        var text = new FormattedText(
            "Arrastra un RAW aquí, o pulsa Abrir RAW",
            System.Globalization.CultureInfo.CurrentUICulture,
            FlowDirection.LeftToRight,
            new Typeface("Segoe UI"),
            16,
            brush,
            VisualTreeHelper.GetDpi(this).PixelsPerDip);

        dc.DrawText(text, new Point(
            Math.Max(0, (ActualWidth - text.Width) / 2),
            Math.Max(0, (ActualHeight - text.Height) / 2)));
    }

    protected override void OnMouseWheel(MouseWheelEventArgs e)
    {
        base.OnMouseWheel(e);
        if (_source is null) return;

        double factor = Math.Pow(1.0018, e.Delta);
        ZoomBy(factor, e.GetPosition(this));
        e.Handled = true;
    }

    protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonDown(e);
        if (_source is null) return;

        Focus();

        if (e.ClickCount == 2)
        {
            if (_fitMode) ActualSize();
            else FitToView();
            e.Handled = true;
            return;
        }

        _dragging = true;
        _lastDrag = e.GetPosition(this);
        CaptureMouse();
        Cursor = Cursors.Hand;
        e.Handled = true;
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (!_dragging || _source is null) return;

        var p = e.GetPosition(this);
        PanBy(p.X - _lastDrag.X, p.Y - _lastDrag.Y);
        _lastDrag = p;
    }

    protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonUp(e);
        if (!_dragging) return;

        _dragging = false;
        ReleaseMouseCapture();
        Cursor = Cursors.Arrow;
        e.Handled = true;
    }
}
