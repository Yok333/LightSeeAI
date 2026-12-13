// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Runtime.InteropServices;
using ImageMagick;

namespace LightSeeAI.Imaging;

/// <summary>
/// Perfil ICC del monitor principal, leído por la API de color de Windows (WCS / mscms).
/// Se usa como destino de la conversión: los píxeles se entregan listos para la pantalla.
/// </summary>
public static class DisplayProfile
{
    [DllImport("gdi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CreateDCW(string? driver, string? device, string? port, IntPtr initData);

    [DllImport("gdi32.dll", SetLastError = true)]
    private static extern bool DeleteDC(IntPtr hdc);

    [DllImport("gdi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool GetICMProfileW(IntPtr hdc, ref uint size, [Out] char[] name);

    private static bool _loaded;
    private static ColorProfile? _profile;
    private static string _name = "sRGB (sin perfil de monitor)";

    public static ColorProfile? Profile => Load().profile;

    public static string Name => Load().name;

    private static (ColorProfile? profile, string name) Load()
    {
        if (_loaded)
        {
            return (_profile, _name);
        }

        _loaded = true;

        IntPtr hdc = IntPtr.Zero;
        try
        {
            hdc = CreateDCW("DISPLAY", null, null, IntPtr.Zero);
            if (hdc == IntPtr.Zero)
            {
                return (_profile, _name);
            }

            uint size = 520;
            var buffer = new char[size];
            if (!GetICMProfileW(hdc, ref size, buffer))
            {
                return (_profile, _name);
            }

            string path = new string(buffer).TrimEnd('\0');
            if (!File.Exists(path))
            {
                return (_profile, _name);
            }

            _profile = new ColorProfile(path);
            _name = Path.GetFileName(path);
        }
        catch
        {
            _profile = null;
            _name = "sRGB (sin perfil de monitor)";
        }
        finally
        {
            if (hdc != IntPtr.Zero)
            {
                DeleteDC(hdc);
            }
        }

        return (_profile, _name);
    }
}
