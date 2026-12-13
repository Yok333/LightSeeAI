// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
using LightSeeAI.Imaging;

namespace LightSeeAI.Controls;

/// <summary>
/// Editor de curva tonal. Se arrastra un punto; clic en el fondo agrega uno;
/// clic derecho quita uno. Los extremos quedan en 0 y 255.
/// </summary>
public sealed class CurveEditor : FrameworkElement
{
    private const double Pad = 10;
    private const double Catch = 12;

    private readonly List<CurvePoint> _points =
        new() { new CurvePoint(0, 0), new CurvePoint(255, 255) };

    private int _dragged = -1;

    public CurveEditor()
    {
        ClipToBounds = true;
        Focusable = false;
        Cursor = Cursors.Cross;
    }

    public event EventHandler? Changed;

    public IReadOnlyList<CurvePoint> Points => _points;

    public void SetPoints(IEnumerable<CurvePoint> points)
    {
        _points.Clear();
        _points.AddRange(DevelopSettings.Sanitize(points));
        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc)
    {
        DrawBackground(dc);

        var line = new Pen(new SolidColorBrush(Color.FromRgb(230, 230, 230)), 1.4);
        line.Freeze();

        var geometry = new StreamGeometry();
        using (var context = geometry.Open())
        {
            context.BeginFigure(ToScreen(_points[0]), false, false);

            for (int i = 1; i < _points.Count; i++)
            {
                context.LineTo(ToScreen(_points[i]), true, false);
            }
        }

        geometry.Freeze();
        dc.DrawGeometry(null, line, geometry);

        var dot = new SolidColorBrush(Color.FromRgb(74, 158, 255));
        dot.Freeze();

        foreach (var point in _points)
        {
            dc.DrawEllipse(Brushes.White, null, ToScreen(point), 3.2, 3.2);
            dc.DrawEllipse(dot, null, ToScreen(point), 2.2, 2.2);
        }
    }

    private void DrawBackground(DrawingContext dc)
    {
        var background = new SolidColorBrush(Color.FromRgb(26, 26, 26));
        background.Freeze();
        dc.DrawRectangle(background, null, new Rect(RenderSize));

        var grid = new Pen(new SolidColorBrush(Color.FromRgb(60, 60, 60)), 1);
        grid.Freeze();

        for (int i = 1; i < 4; i++)
        {
            double x = Pad + (i * (RenderSize.Width - (2 * Pad)) / 4);
            double y = Pad + (i * (RenderSize.Height - (2 * Pad)) / 4);
            dc.DrawLine(grid, new Point(x, Pad), new Point(x, RenderSize.Height - Pad));
            dc.DrawLine(grid, new Point(Pad, y), new Point(RenderSize.Width - Pad, y));
        }

        var diagonal = new Pen(new SolidColorBrush(Color.FromRgb(80, 80, 80)), 1)
        {
            DashStyle = new DashStyle(new double[] { 3, 3 }, 0)
        };
        diagonal.Freeze();
        dc.DrawLine(diagonal, new Point(Pad, RenderSize.Height - Pad), new Point(RenderSize.Width - Pad, Pad));
    }

    private Point ToScreen(CurvePoint point)
    {
        double width = Math.Max(1, RenderSize.Width - (2 * Pad));
        double height = Math.Max(1, RenderSize.Height - (2 * Pad));

        return new Point(Pad + (point.X / 255.0 * width), RenderSize.Height - Pad - (point.Y / 255.0 * height));
    }

    private CurvePoint ToCurve(Point screen)
    {
        double width = Math.Max(1, RenderSize.Width - (2 * Pad));
        double height = Math.Max(1, RenderSize.Height - (2 * Pad));

        return new CurvePoint(
            Math.Clamp((screen.X - Pad) / width * 255, 0, 255),
            Math.Clamp((RenderSize.Height - Pad - screen.Y) / height * 255, 0, 255));
    }

    private int Nearest(Point screen)
    {
        int best = -1;
        double distance = Catch;

        for (int i = 0; i < _points.Count; i++)
        {
            var offset = ToScreen(_points[i]) - screen;
            double length = offset.Length;

            if (length <= distance)
            {
                distance = length;
                best = i;
            }
        }

        return best;
    }

    protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonDown(e);

        var position = e.GetPosition(this);
        int index = Nearest(position);

        if (index < 0)
        {
            var point = ToCurve(position);
            index = Insert(point);

            if (index < 0) return;

            Changed?.Invoke(this, EventArgs.Empty);
        }

        _dragged = index;
        CaptureMouse();
        InvalidateVisual();
        e.Handled = true;
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (_dragged < 0) return;

        var point = ToCurve(e.GetPosition(this));
        double min = _dragged == 0 ? 0 : _points[_dragged - 1].X + 1;
        double max = _dragged == _points.Count - 1 ? 255 : _points[_dragged + 1].X - 1;

        _points[_dragged] = new CurvePoint(
            Math.Clamp(point.X, min, max),
            point.Y);

        InvalidateVisual();
        Changed?.Invoke(this, EventArgs.Empty);
        e.Handled = true;
    }

    protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonUp(e);

        if (_dragged >= 0)
        {
            _dragged = -1;
            ReleaseMouseCapture();
            Changed?.Invoke(this, EventArgs.Empty);
            e.Handled = true;
        }
    }

    protected override void OnMouseRightButtonDown(MouseButtonEventArgs e)
    {
        base.OnMouseRightButtonDown(e);

        int index = Nearest(e.GetPosition(this));
        if (index <= 0 || index >= _points.Count - 1) return;

        _points.RemoveAt(index);
        InvalidateVisual();
        Changed?.Invoke(this, EventArgs.Empty);
        e.Handled = true;
    }

    /// <summary>Agrega un punto manteniendo el orden de X.</summary>
    private int Insert(CurvePoint point)
    {
        for (int i = 0; i < _points.Count - 1; i++)
        {
            double left = _points[i].X;
            double right = _points[i + 1].X;

            if (point.X <= left || point.X >= right) continue;
            if (right - left < 4) return -1;

            _points.Insert(i + 1, point);
            return i + 1;
        }

        return -1;
    }
}
