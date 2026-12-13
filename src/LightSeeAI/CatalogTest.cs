// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using System.Text;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LightSeeAI.Catalog;

namespace LightSeeAI;

/// <summary>
/// Prueba del catálogo: guarda metadatos, estrellas, colores y palabras clave,
/// cierra la base, la vuelve a abrir y comprueba que todo sigue y que los filtros
/// devuelven lo que corresponde.
/// </summary>
public static class CatalogTest
{
    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int Run(string? textPath)
    {
        Log.Clear();
        _failures = 0;

        string work = Path.Combine(Path.GetTempPath(), "lightseeai-catalogtest");
        string database = Path.Combine(Path.GetTempPath(), "lightseeai-catalogtest.db");

        try
        {
            DeleteFolder(work);
            Directory.CreateDirectory(work);
            DeleteDatabase(database);

            var photos = new List<string>();
            for (int i = 0; i < 6; i++)
            {
                string path = Path.Combine(work, $"IMG_{i}.jpg");
                CreateJpeg(path, 320, 200, i * 30);
                photos.Add(path);
            }

            // Otra carpeta con una foto que todavía no se indexa.
            string newDir = Path.Combine(work, "nueva");
            Directory.CreateDirectory(newDir);
            string fresh = Path.Combine(newDir, "nueva.jpg");
            CreateJpeg(fresh, 320, 200, 210);

            using (var catalog = new PhotoCatalog(database))
            {
                foreach (string path in photos)
                {
                    ThumbnailBuilder.EnsureCached(path, CancellationToken.None);
                    catalog.Queue(MetadataReader.Read(path), path);
                }

                Check("guardar: filas escritas", catalog.Flush() == 6, "6 fotos");

                // Marcar una foto que todavía no se indexó: no se pierde la marca.
                catalog.SaveMarks(fresh, 3, "");
                var early = catalog.LoadFolder(newDir);
                Check("marca antes de indexar", early.Count == 1 && early[0].Rating == 3,
                    $"{early.Count} fila, estrellas {(early.Count == 1 ? early[0].Rating : -1)}");

                catalog.Queue(MetadataReader.Read(fresh), fresh);
                catalog.Flush();
                var indexed = catalog.LoadFolder(newDir);
                Check("marca sigue al indexar",
                    indexed.Count == 1 && indexed[0].Rating == 3 && indexed[0].Color == "",
                    $"{indexed.Count} fila, estrellas {(indexed.Count == 1 ? indexed[0].Rating : -1)}");

                catalog.SaveMarks(photos[0], 5, "");
                catalog.SaveMarks(photos[1], 3, "");
                catalog.SaveMarks(photos[2], 1, "red");
                catalog.SaveMarks(photos[3], 0, "green");
                catalog.SaveKeywords(photos[0], new[] { "playa", "verano" });
                catalog.SaveKeywords(photos[2], new[] { "playa", "PLaya" });
                catalog.LastFolder = work;

                catalog.Flush();
            }

            // Copia de seguridad y revisión de integridad.
            string backups = Path.Combine(Path.GetTempPath(), "lightseeai-catalogtest-backups");
            DeleteFolder(backups);
            PhotoCatalog.UseBackupFolderForTest(backups);

            using (var catalog = new PhotoCatalog(database))
            {
                var health = catalog.CheckIntegrity();
                Check("integridad: sana", health.Ok, health.Detail);

                string backup = catalog.Backup();
                Check("copia: se escribe", File.Exists(backup) && new FileInfo(backup).Length > 0,
                    Path.GetFileName(backup));

                using (var copy = new PhotoCatalog(backup))
                {
                    var rows = copy.LoadFolder(work);
                    Check("copia: se puede abrir", rows.Count == 6, $"{rows.Count} fotos");
                }

                string? again = catalog.BackupIfDue(TimeSpan.FromDays(1));
                Check("copia: no repite", again is null, "ya hay una de hoy");
            }

            PhotoCatalog.UseBackupFolderForTest(null);
            DeleteFolder(backups);

            // Base cerrada y abierta de nuevo: todo debe seguir ahí.
            using (var catalog = new PhotoCatalog(database))
            {
                var all = catalog.LoadFolder(work);
                Check("persiste: filas", all.Count == 6, $"{all.Count} fotos");

                var top = all.FirstOrDefault(row => row.Path == photos[0]);
                Check("persiste: estrellas", top is { Rating: 5 }, $"estrellas {top?.Rating}");

                var red = all.FirstOrDefault(row => row.Path == photos[2]);
                Check("persiste: color", red?.Color == "red", red?.Color ?? "sin color");
                Check("persiste: palabras", red is not null && red.Keywords.Count == 1,
                    red is null ? "sin fila" : string.Join(", ", red.Keywords));

                var expected = MetadataReader.Read(photos[0]);
                var metadata = top?.Metadata;
                Check("persiste: metadatos",
                    metadata is not null &&
                    metadata.Width == expected.Width &&
                    metadata.Height == expected.Height &&
                    metadata.Orientation == expected.Orientation &&
                    metadata.Camera == expected.Camera,
                    $"{metadata?.Width}×{metadata?.Height}  {metadata?.Camera}");

                // Un RAW real, si está a mano, trae tamaños y cámara de verdad.
                string sample = Path.Combine(Path.GetTempPath(), "sample40d.CR2");
                if (File.Exists(sample))
                {
                    var raw = MetadataReader.Read(sample);
                    catalog.Queue(raw, sample);
                    catalog.Flush();

                    var row = catalog.LoadFolder(Path.GetTempPath()).FirstOrDefault(r => r.Path == sample);
                    Check("persiste: RAW",
                        row is not null && row.Metadata.Width == raw.Width &&
                        row.Metadata.Height == raw.Height &&
                        row.Metadata.Camera == "Canon EOS 40D",
                        $"{row?.Metadata.Width}×{row?.Metadata.Height}  {row?.Metadata.Camera}");
                }

                Check("filtro: 4 o más estrellas", catalog.SearchPaths(work, 4).Count == 1, "1 foto");
                Check("filtro: 3 o más estrellas", catalog.SearchPaths(work, 3).Count == 2, "2 fotos");
                Check("filtro: color rojo", catalog.SearchPaths(work, 0, "red").Count == 1, "1 foto");
                Check("filtro: verde", catalog.SearchPaths(work, 0, "green").Count == 1, "1 foto");
                Check("filtro: palabra playa", catalog.SearchPaths(work, 0, "", "playa").Count == 2, "2 fotos");
                Check("filtro: playa y 5 estrellas", catalog.SearchPaths(work, 5, "", "playa").Count == 1, "1 foto");
                Check("filtro: color sin fotos", catalog.SearchPaths(work, 0, "purple").Count == 0, "0 fotos");

                var some = catalog.LoadPhotos(new[] { photos[0], photos[5] });
                Check("por ruta: solo las pedidas",
                    some.Count == 2 && some.ContainsKey(photos[0]) && some[photos[0]].Rating == 5,
                    $"{some.Count} filas");

                Check("buscar: nombre", catalog.SearchPaths(work, 0, "", "", "IMG_3").Count == 1, "1 foto");
                Check("buscar: palabra parcial", catalog.SearchPaths(work, 0, "", "", "play").Count == 2, "2 fotos");
                Check("buscar: sin mayúsculas", catalog.SearchPaths(work, 0, "", "", "PLAYA").Count == 2, "2 fotos");
                Check("buscar: comodines literales", catalog.SearchPaths(work, 0, "", "", "%").Count == 0, "0 fotos");
                Check("buscar: vacío", catalog.SearchPaths(work, 0, "", "", "").Count == 6, "6 fotos");
                Check("buscar: con palabra clave", catalog.SearchPaths(work, 0, "", "playa", "IMG_0").Count == 1, "1 foto");
                Check("buscar: con 5 estrellas", catalog.SearchPaths(work, 5, "", "", "IMG_0").Count == 1, "1 foto");

                var keywords = catalog.Keywords(work);
                Check("palabras: lista", keywords.Contains("playa") && keywords.Contains("verano"),
                    string.Join(", ", keywords));

                Check("palabras: sin repetir", keywords.Count(name => name == "playa") == 1, "una sola playa");
                Check("carpeta: última", catalog.LastFolder == work, catalog.LastFolder ?? "sin valor");

                var stamps = catalog.Stamps(work);
                var stamp = stamps.TryGetValue(photos[0], out var value) ? value : default;
                Check("sellos: tamaño y fecha", stamp.Size > 0 && stamp.Ticks > 0,
                    $"{stamp.Size} bytes");

                File.Delete(photos[4]);
                var pruned = catalog.PruneMissing(work, Directory.GetFiles(work));
                Check("faltante: se borra", pruned.Count == 1 && catalog.LoadFolder(work).Count == 5,
                    $"borradas {pruned.Count}");
            }

            // Y una tercera apertura, para confirmar el borrado.
            using (var catalog = new PhotoCatalog(database))
            {
                Check("faltante: sigue fuera", catalog.LoadFolder(work).Count == 5,
                    $"{catalog.LoadFolder(work).Count} fotos");
            }

            // La ventana guarda al marcar y vuelve a leer al abrirse otra vez.
            string uiDatabase = Path.Combine(Path.GetTempPath(), "lightseeai-catalogtest-ui.db");
            DeleteDatabase(uiDatabase);

            var first = NewWindow(uiDatabase);
            first.LoadFolderForTest(work, loadThumbs: false);
            Check("ventana: ve la carpeta", first.PhotoCount == 5, $"{first.PhotoCount} fotos");

            first.RateForTest(0, 4);
            first.CycleColorForTest(0);

            string sidecar = XmpSidecar.PathFor(first.VisiblePaths[0]);
            Check("xmp: al marcar se escribe", File.Exists(sidecar), sidecar);

            first.Close();

            var second = NewWindow(uiDatabase);
            second.LoadFolderForTest(work, loadThumbs: false);

            Check("ventana: estrellas al reabrir", second.RatingForTest(0) == 4,
                $"estrellas {second.RatingForTest(0)}");
            Check("ventana: color al reabrir", second.ColorForTest(0) == "red",
                second.ColorForTest(0) is { Length: > 0 } color ? color : "sin color");

            second.FilterForTest(4, "", "");
            Check("ventana: filtro de estrellas", second.PhotoCount == 1, $"{second.PhotoCount} fotos");

            second.FilterForTest(0, "", "");
            Check("ventana: quitar filtro", second.PhotoCount == 5, $"{second.PhotoCount} fotos");

            second.SearchForTest("img_0");
            Check("ventana: buscar nombre", second.PhotoCount == 1, $"{second.PhotoCount} fotos");

            second.SearchForTest("IMG");
            Check("ventana: buscar parcial", second.PhotoCount == 5, $"{second.PhotoCount} fotos");

            second.SearchForTest("zzz");
            Check("ventana: buscar sin resultados", second.PhotoCount == 0, $"{second.PhotoCount} fotos");

            second.SearchForTest("");
            Check("ventana: limpiar búsqueda", second.PhotoCount == 5, $"{second.PhotoCount} fotos");

            // Selección múltiple: estrellas, color y palabras en lote, y deshacer.
            second.SelectAllForTest();
            Check("selección: todas", second.SelectionCountForTest == 5,
                $"{second.SelectionCountForTest} fotos");

            second.SelectOnlyForTest(0);
            second.ToggleForTest(1);
            Check("selección: dos", second.SelectionCountForTest == 2,
                $"{second.SelectionCountForTest} fotos");

            second.SelectRangeForTest(1, 3);
            Check("selección: tramo", second.SelectionCountForTest == 3,
                $"{second.SelectionCountForTest} fotos");

            second.SelectOnlyForTest(0);
            second.ToggleForTest(1);

            second.RateSelectionForTest(3);
            Check("lote: estrellas",
                second.RatingForTest(0) == 3 && second.RatingForTest(1) == 3,
                $"estrellas {second.RatingForTest(0)} y {second.RatingForTest(1)}");

            second.ColorSelectionForTest("blue");
            Check("lote: color",
                second.ColorForTest(0) == "blue" && second.ColorForTest(1) == "blue",
                $"{second.ColorForTest(0)} y {second.ColorForTest(1)}");

            second.KeywordsForTest("mar, sol");
            Check("lote: palabras",
                second.KeywordsForTest(0).Contains("mar") && second.KeywordsForTest(1).Contains("sol"),
                $"{second.KeywordsForTest(0).Count} y {second.KeywordsForTest(1).Count} palabras");

            second.UndoForTest();
            Check("deshacer: palabras", second.KeywordsForTest(0).Count == 0,
                $"{second.KeywordsForTest(0).Count} palabras");

            second.UndoForTest();
            Check("deshacer: color", second.ColorForTest(0) == "red",
                second.ColorForTest(0) is { Length: > 0 } undoneColor ? undoneColor : "sin color");

            second.UndoForTest();
            Check("deshacer: estrellas",
                second.RatingForTest(0) == 4 && second.RatingForTest(1) == 0,
                $"estrellas {second.RatingForTest(0)} y {second.RatingForTest(1)}");

            Check("deshacer: se vacía", second.UndoCountForTest == 0, $"{second.UndoCountForTest} cambios");

            // Abrir otra carpeta reemplaza la lista, no la suma.
            second.LoadFolderForTest(newDir, loadThumbs: false);
            Check("ventana: otra carpeta", second.PhotoCount == 1, $"{second.PhotoCount} fotos");

            second.Close();
            DeleteDatabase(uiDatabase);

            // El .xmp es la red de seguridad: sin catálogo, las marcas vuelven.
            string recovered = Path.Combine(Path.GetTempPath(), "lightseeai-catalogtest-xmp.db");
            DeleteDatabase(recovered);

            using (var catalog = new PhotoCatalog(recovered))
            {
                int imported = catalog.ImportSidecars(work);
                var row = catalog.LoadFolder(work).FirstOrDefault(found => found.Path == photos[0]);
                Check("xmp: vuelve sin catálogo",
                    imported == 1 && row is { Rating: 4, Color: "red" },
                    $"{imported} fotos, estrellas {row?.Rating}, {row?.Color}");

                int again = catalog.ImportSidecars(work);
                Check("xmp: repetir no cambia", again == 0, $"{again} fotos");

                // Si el archivo dice otra cosa, gana el archivo.
                catalog.SaveMarks(photos[0], 1, "");
                XmpSidecar.Write(photos[0], new XmpMarks(5, "blue", new[] { "playa" }));

                int changed = catalog.ImportSidecars(work);
                var after = catalog.LoadFolder(work).First(found => found.Path == photos[0]);
                Check("xmp: gana el archivo",
                    changed == 1 && after.Rating == 5 && after.Color == "blue" && after.Keywords.Contains("playa"),
                    $"estrellas {after.Rating}, {after.Color}, {after.Keywords.Count} palabras");
            }

            DeleteDatabase(recovered);
        }
        catch (Exception ex)
        {
            Log.AppendLine("ERROR  " + ex);
            _failures++;
        }
        finally
        {
            DeleteDatabase(database);
            DeleteFolder(work);
        }

        Log.AppendLine();
        Log.AppendLine(_failures == 0 ? "resultado   todo pasa" : $"resultado   {_failures} fallo(s)");

        if (textPath is not null) File.WriteAllText(textPath, Log.ToString());

        return _failures == 0 ? 0 : 1;
    }

    private static MainWindow NewWindow(string database)
    {
        var window = new MainWindow
        {
            Width = 1240,
            Height = 820,
            WindowStartupLocation = System.Windows.WindowStartupLocation.Manual,
            Left = -4000,
            Top = -300,
            ShowInTaskbar = false,
            ShowActivated = false,
        };

        window.UseCatalogForTest(database);
        window.Show();
        window.UpdateLayout();
        return window;
    }

    private static void Check(string name, bool ok, string detail)
    {
        Log.AppendLine((ok ? "PASA  " : "FALLA ") + name.PadRight(30) + detail);
        if (!ok) _failures++;
    }

    private static void CreateJpeg(string path, int width, int height, int tint)
    {
        int stride = width * 4;
        var pixels = new byte[stride * height];

        for (int y = 0; y < height; y++)
        {
            for (int x = 0; x < width; x++)
            {
                int i = (y * stride) + (x * 4);
                pixels[i] = (byte)((x + tint) % 256);
                pixels[i + 1] = (byte)((y + tint) % 256);
                pixels[i + 2] = (byte)((x + y + tint) % 256);
                pixels[i + 3] = 255;
            }
        }

        var bitmap = BitmapSource.Create(width, height, 96, 96, PixelFormats.Bgra32, null, pixels, stride);

        var encoder = new JpegBitmapEncoder { QualityLevel = 85 };
        encoder.Frames.Add(BitmapFrame.Create(bitmap));

        using var stream = File.Create(path);
        encoder.Save(stream);
    }

    private static void DeleteDatabase(string path)
    {
        foreach (string suffix in new[] { "", "-wal", "-shm" })
        {
            try
            {
                if (File.Exists(path + suffix)) File.Delete(path + suffix);
            }
            catch
            {
                // Si queda el archivo, la prueba igual informa el resultado.
            }
        }
    }

    private static void DeleteFolder(string path)
    {
        try
        {
            if (Directory.Exists(path)) Directory.Delete(path, recursive: true);
        }
        catch
        {
            // Igual que arriba.
        }
    }
}
