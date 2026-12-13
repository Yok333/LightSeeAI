// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Windows;
using LightSeeAI.Catalog;

namespace LightSeeAI;

public partial class App : Application
{
    public App()
    {
        // El idioma elegido la última vez; inglés si no hay archivo.
        Localization.Load();

        // Un fallo se guarda en un archivo antes de que la ventana se cierre.
        DispatcherUnhandledException += (_, args) => WriteCrash(args.Exception, "interfaz");
        AppDomain.CurrentDomain.UnhandledException += (_, args) =>
            WriteCrash(args.ExceptionObject as Exception, "proceso");
    }

    /// <summary>Carpeta de datos del programa: catálogo, caché y registro.</summary>
    public static string DataFolder => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LightSeeAI");

    /// <summary>Registro de errores; sirve para los informes de fallo.</summary>
    public static string CrashLogPath => Path.Combine(DataFolder, "errors.log");

    /// <summary>Agrega un error al registro. Nunca tira excepción. Devuelve la ruta.</summary>
    internal static string WriteCrash(Exception? error, string where, string? logFile = null)
    {
        try
        {
            string target = logFile ?? CrashLogPath;
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);

            if (File.Exists(target) && new FileInfo(target).Length > 1_000_000)
            {
                File.Move(target, target + ".old", overwrite: true);
            }

            string text =
                $"--- {DateTime.Now:yyyy-MM-dd HH:mm:ss} [{where}] " +
                $"Windows {Environment.OSVersion.Version} / .NET {Environment.Version}\n" +
                (error?.ToString() ?? "(sin excepción)") + "\n\n";

            File.AppendAllText(target, text);
            return target;
        }
        catch
        {
            return "";
        }
    }

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        // Modo sin ventana para comprobar la decodificación y el color:
        // LightSeeAI.exe --selftest <archivo> [salida.png] [salida.txt]
        if (e.Args.Length >= 2 && e.Args[0] == "--selftest")
        {
            int code = SelfTest.Run(
                e.Args[1],
                e.Args.Length > 2 ? e.Args[2] : null,
                e.Args.Length > 3 ? e.Args[3] : null);

            Finish(code);
            return;
        }

        // Indexado de una carpeta sin ventana: LightSeeAI.exe --index <carpeta> <salida.txt>
        if (e.Args.Length >= 2 && e.Args[0] == "--index")
        {
            Finish(IndexTest.Run(e.Args[1], e.Args.Length > 2 ? e.Args[2] : null));
            return;
        }

        // Dibujo de la ventana a PNG sin mostrarla: LightSeeAI.exe --render <archivo> <salida.png>
        if (e.Args.Length >= 3 && e.Args[0] == "--render")
        {
            Finish(RenderShot.Run(e.Args[1], e.Args[2]));
            return;
        }

        // Catálogo: persistencia y filtros.
        // LightSeeAI.exe --catalogtest [salida.txt]
        if (e.Args.Length >= 1 && e.Args[0] == "--catalogtest")
        {
            Finish(CatalogTest.Run(e.Args.Length > 1 ? e.Args[1] : null));
            return;
        }

        // Limpieza de la caché de miniaturas:
        // LightSeeAI.exe --cachetest [salida.txt]  |  LightSeeAI.exe --cacheclean [salida.txt]
        if (e.Args.Length >= 1 && e.Args[0] == "--cachetest")
        {
            Finish(CacheTest.Run(e.Args.Length > 1 ? e.Args[1] : null));
            return;
        }

        if (e.Args.Length >= 1 && e.Args[0] == "--cacheclean")
        {
            Finish(CacheTest.RunClean(e.Args.Length > 1 ? e.Args[1] : null));
            return;
        }

        // Revelado: tubería, .xmp, exportación y vista previa.
        // LightSeeAI.exe --developtest [salida.txt]
        if (e.Args.Length >= 1 && e.Args[0] == "--developtest")
        {
            Finish(DevelopTest.Run(e.Args.Length > 1 ? e.Args[1] : null));
            return;
        }

        // Dos carpetas seguidas por el camino real de «Abrir carpeta…»:
        // LightSeeAI.exe --foldertest [salida.txt]
        if (e.Args.Length >= 1 && e.Args[0] == "--foldertest")
        {
            Finish(FolderSwitchTest.Run(e.Args.Length > 1 ? e.Args[1] : null));
            return;
        }

        // Arranque y desplazamiento con una carpeta grande, en un catálogo aparte:
        // LightSeeAI.exe --startuptest <carpeta> [catálogo.db | -] [salida.txt]
        if (e.Args.Length >= 2 && e.Args[0] == "--startuptest")
        {
            string? database = e.Args.Length > 2 && e.Args[2] != "-" ? e.Args[2] : null;
            Finish(StartupTest.Run(e.Args[1], database, e.Args.Length > 3 ? e.Args[3] : null));
            return;
        }

        // Escala: 50 000 fotos en la cuadrícula.
        // LightSeeAI.exe --scaletest <fotos> [salida.txt]
        if (e.Args.Length >= 2 && e.Args[0] == "--scaletest")
        {
            int count = int.TryParse(e.Args[1], out int value) ? value : 50000;
            Finish(ScaleTest.Run(count, e.Args.Length > 2 ? e.Args[2] : null));
            return;
        }

        // Memoria de la vista de contactos:
        // LightSeeAI.exe --gallerytest <carpeta> <salida.txt> [salida.png]
        if (e.Args.Length >= 2 && e.Args[0] == "--gallerytest")
        {
            Finish(GalleryTest.Run(
                e.Args[1],
                e.Args.Length > 2 ? e.Args[2] : null,
                e.Args.Length > 3 ? e.Args[3] : null));
            return;
        }

        // Prueba del visor sin pantalla:
        // LightSeeAI.exe --viewtest <raw> <salida.txt> [salida.png] [raw de referencia]
        if (e.Args.Length >= 2 && e.Args[0] == "--viewtest")
        {
            Finish(ViewerTest.Run(
                e.Args[1],
                e.Args.Length > 2 ? e.Args[2] : null,
                e.Args.Length > 3 ? e.Args[3] : null,
                e.Args.Length > 4 ? e.Args[4] : null));
            return;
        }

        // Lo mismo con una carpeta indexada: LightSeeAI.exe --render-folder <carpeta> <salida.png> [buscar]
        if (e.Args.Length >= 3 && e.Args[0] == "--render-folder")
        {
            Finish(RenderShot.RunFolder(e.Args[1], e.Args[2], e.Args.Length > 3 ? e.Args[3] : null));
            return;
        }

        // Aviso de archivo existente: LightSeeAI.exe --render-exists <salida.png>
        if (e.Args.Length >= 2 && e.Args[0] == "--render-exists")
        {
            Finish(RenderShot.RunExportExists(e.Args[1]));
            return;
        }

        // Con el carrusel de abajo: LightSeeAI.exe --render-strip <carpeta> <salida.png>
        if (e.Args.Length >= 3 && e.Args[0] == "--render-strip")
        {
            Finish(RenderShot.RunFilmstrip(e.Args[1], e.Args[2]));
            return;
        }

        // Etiquetado con IA: LightSeeAI.exe --aitest <foto> <salida.txt>
        if (e.Args.Length >= 3 && e.Args[0] == "--aitest")
        {
            Finish(AiTest.Run(e.Args[1], e.Args[2]));
            return;
        }

        // 200 000 fotos en el catálogo: LightSeeAI.exe --perftest <carpeta> <salida.txt>
        if (e.Args.Length >= 3 && e.Args[0] == "--perftest")
        {
            Finish(PerfTest.Run(e.Args[1], e.Args[2]));
            return;
        }

        // Formato del .xmp: LightSeeAI.exe --xmpcheck <carpeta> <salida.txt>
        if (e.Args.Length >= 3 && e.Args[0] == "--xmpcheck")
        {
            Finish(XmpCheckTest.Run(e.Args[1], e.Args[2]));
            return;
        }

        // Registro de errores: LightSeeAI.exe --crashtest <carpeta> <salida.txt>
        if (e.Args.Length >= 3 && e.Args[0] == "--crashtest")
        {
            var log = WriteCrash(new InvalidOperationException("prueba del registro de errores"),
                "prueba", e.Args[1]);

            bool ok = log.Length > 0 && File.Exists(log) &&
                      File.ReadAllText(log).Contains("prueba del registro de errores");

            File.WriteAllText(e.Args[2], (ok ? "PASA  " : "FALLA ") + "registro de errores: " + log + "\n");
            Finish(ok ? 0 : 1);
            return;
        }

        var window = new MainWindow();
        window.Show();

        // Vuelve a la última carpeta con su lista guardada.
        window.RestoreLastFolder();

        // Limpieza de la caché en segundo plano, sin frenar la ventana.
        _ = Task.Run(ThumbnailCache.Cleanup);

        // Abrir una carpeta o un archivo pasado por la línea de comandos.
        if (e.Args.Length > 0 && Directory.Exists(e.Args[0]))
        {
            _ = window.OpenFolderAsync(e.Args[0]);
        }
        else if (e.Args.Length > 0 && File.Exists(e.Args[0]))
        {
            _ = window.OpenAsync(e.Args[0]);
        }
    }

    /// <summary>Sale con el código de la prueba, para que la CI lo vea.</summary>
    private void Finish(int code)
    {
        Environment.ExitCode = code;
        Shutdown(code);
    }
}
