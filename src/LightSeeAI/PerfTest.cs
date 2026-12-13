// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.IO;
using System.Text;
using LightSeeAI.Catalog;
using Microsoft.Data.Sqlite;

namespace LightSeeAI;

/// <summary>
/// Mide el catálogo con 200 000 fotos, por el mismo camino de lectura que usa la
/// ventana. Las filas se generan por SQL en una transacción; lo que se mide es la
/// consulta, no el armado de la prueba. No toca archivos de fotos: el índice ya
/// tiene las rutas, y la ventana las lee de la base.
/// </summary>
public static class PerfTest
{
    private const int Photos = 200_000;

    /// <summary>Límites amplios: son un aviso de que algo se rompió, no una meta.</summary>
    private const double OpenLimitMs = 3000;
    private const double QueryLimitMs = 3000;
    private const double PageLimitMs = 800;
    private const double MemoryLimitMb = 1536;

    private static readonly StringBuilder Log = new();
    private static int _failures;

    public static int Run(string workFolder, string outPath)
    {
        Log.Clear();
        _failures = 0;

        string work = Path.Combine(
            string.IsNullOrWhiteSpace(workFolder) ? Path.GetTempPath() : workFolder, "lightseeai-perftest");
        string database = Path.Combine(Path.GetTempPath(), "lightseeai-perftest.db");

        try
        {
            Directory.CreateDirectory(work);

            // Las rutas del catálogo se comparan como texto: usar la forma completa y sin barra final.
            work = Path.GetFullPath(work);

            DeleteFile(database);
            DeleteFile(database + "-wal");
            DeleteFile(database + "-shm");

            Say("LightSeeAI — rendimiento con 200 000 fotos");
            Say("carpeta    " + work);
            Say("método     200 000 filas por SQL en una transacción; lectura por PhotoCatalog");

            double fill = Fill(database, work);
            Say($"armado     {fill:0} ms (no entra en las medidas)");

            var size = new FileInfo(database).Length / (1024.0 * 1024.0);
            Say($"catálogo   {size:0.0} MB");

            using var catalog = new PhotoCatalog(database);

            var stamps = Median(() => catalog.Stamps(work));
            Check("abrir carpeta: marcas", stamps < OpenLimitMs,
                $"{stamps:0.0} ms, {catalog.Stamps(work).Count:N0} filas");

            var list = Median(() => catalog.SearchPaths(work));
            Check("abrir carpeta: lista", list < OpenLimitMs,
                $"{list:0.0} ms, {catalog.SearchPaths(work).Count:N0} rutas");

            var allPaths = catalog.SearchPaths(work);
            var page = Median(() => catalog.LoadPhotos(allPaths.Take(60).ToList()));
            Check("cuadrícula: 60 fichas", page < PageLimitMs,
                $"{page:0.0} ms, {catalog.LoadPhotos(allPaths.Take(60).ToList()).Count} filas");

            var stars = Median(() => catalog.SearchPaths(work, 3));
            Check("filtro: 3 estrellas o más", stars < QueryLimitMs,
                $"{stars:0.0} ms, {catalog.SearchPaths(work, 3).Count:N0} rutas");

            var words = Median(() => catalog.SearchPaths(work, 0, "", "perro"));
            Check("filtro: palabra perro", words < QueryLimitMs,
                $"{words:0.0} ms, {catalog.SearchPaths(work, 0, "", "perro").Count:N0} rutas");

            var text = Median(() => catalog.SearchPaths(work, 0, "", "", "IMG_15"));
            Check("búsqueda: IMG_15", text < QueryLimitMs,
                $"{text:0.0} ms, {catalog.SearchPaths(work, 0, "", "", "IMG_15").Count:N0} rutas");

            var keywordNames = Median(() => catalog.Keywords(work));
            Check("filtros: combos de palabras", keywordNames < QueryLimitMs,
                $"{keywordNames:0.0} ms, {catalog.Keywords(work).Count} palabras");

            // Cargar todas las marcas y retenerlas: es lo peor que puede hacer la ventana.
            GC.Collect();
            GC.WaitForPendingFinalizers();
            long before = GC.GetTotalMemory(true);

            var full = catalog.LoadFolder(work);
            long after = GC.GetTotalMemory(false);
            double held = (after - before) / (1024.0 * 1024.0);

            Check("memoria: 200 000 fichas", held < MemoryLimitMb && full.Count == Photos,
                $"{held:0} MB de memoria administrada, {full.Count:N0} fichas");

            Say($"detalle     memoria del proceso {WorkingSetMb()} MB");

            Say("");
            Say(_failures == 0 ? "resultado   todo pasa" : $"resultado   {_failures} fallas");
        }
        catch (Exception ex)
        {
            _failures++;
            Say("ERROR " + ex.GetType().Name + ": " + ex.Message);
            Say("");
            Say("resultado   error");
        }
        finally
        {
            DeleteFile(database);
            DeleteFile(database + "-wal");
            DeleteFile(database + "-shm");
            try
            {
                if (Directory.Exists(work)) Directory.Delete(work, recursive: true);
            }
            catch (IOException)
            {
                // Una carpeta que no se puede borrar no cambia el resultado.
            }

            if (outPath.Length > 0) File.WriteAllText(outPath, Log.ToString());
        }

        return _failures == 0 ? 0 : 1;
    }

    /// <summary>Inserta las filas y las palabras clave, y devuelve el tiempo en ms.</summary>
    private static double Fill(string database, string folder)
    {
        using (var catalog = new PhotoCatalog(database))
        {
            // Solo crea el esquema.
        }

        var watch = Stopwatch.StartNew();

        using (var db = new SqliteConnection($"Data Source={database}"))
        {
            db.Open();
            using var transaction = db.BeginTransaction();

            using (var insert = db.CreateCommand())
            {
                insert.Transaction = transaction;
                insert.CommandText = """
                    INSERT INTO photo(path, folder, name, size, mtime, width, height, camera, lens,
                                      taken, iso, aperture, exposure, focal, orientation, rating, color)
                    VALUES ($path, $folder, $name, 1000, $mtime,
                            ($id % 6000) + 1, ($id % 4000) + 1, 'Prueba', 'Prueba',
                            '2026-01-01 10:00:00', '100', 'f/4', '1/250', '35 mm', 1,
                            $id % 6, $color);
                    """;

                var path = insert.Parameters.Add("$path", SqliteType.Text);
                var folderName = insert.Parameters.Add("$folder", SqliteType.Text);
                var name = insert.Parameters.Add("$name", SqliteType.Text);
                var time = insert.Parameters.Add("$mtime", SqliteType.Integer);
                var id = insert.Parameters.Add("$id", SqliteType.Integer);
                var color = insert.Parameters.Add("$color", SqliteType.Text);

                folderName.Value = folder;
                time.Value = DateTime.UtcNow.Ticks;

                for (int i = 1; i <= Photos; i++)
                {
                    path.Value = Path.Combine(folder, $"IMG_{i:D6}.jpg");
                    name.Value = $"IMG_{i:D6}.jpg";
                    id.Value = i;
                    color.Value = (i % 13) switch { 0 => "red", 1 => "green", _ => "" };
                    insert.ExecuteNonQuery();
                }
            }

            using (var words = db.CreateCommand())
            {
                words.Transaction = transaction;
                words.CommandText = """
                    INSERT INTO keyword(name) VALUES ('playa'), ('perro'), ('montaña');

                    INSERT INTO photo_keyword(photo_id, keyword_id)
                    SELECT id, (SELECT id FROM keyword WHERE name = 'playa') FROM photo WHERE id % 5 = 0;
                    INSERT INTO photo_keyword(photo_id, keyword_id)
                    SELECT id, (SELECT id FROM keyword WHERE name = 'perro') FROM photo WHERE id % 7 = 0;
                    INSERT INTO photo_keyword(photo_id, keyword_id)
                    SELECT id, (SELECT id FROM keyword WHERE name = 'montaña') FROM photo WHERE id % 11 = 0;
                    """;
                words.ExecuteNonQuery();
            }

            transaction.Commit();
        }

        watch.Stop();
        return watch.Elapsed.TotalMilliseconds;
    }

    /// <summary>Mediana de tres corridas, sin contar la primera (calienta el caché).</summary>
    private static double Median(Action action)
    {
        action();

        var times = new List<double>();
        for (int i = 0; i < 3; i++)
        {
            var watch = Stopwatch.StartNew();
            action();
            watch.Stop();
            times.Add(watch.Elapsed.TotalMilliseconds);
        }

        times.Sort();
        return times[1];
    }

    private static double WorkingSetMb()
        => Process.GetCurrentProcess().WorkingSet64 / (1024.0 * 1024.0);

    private static void Check(string name, bool ok, string detail)
    {
        if (!ok) _failures++;

        Log.AppendLine($"{name,-30} {(ok ? "PASA" : "FALLA"),-6} {detail}".TrimEnd());
    }

    private static void Say(string line) => Log.AppendLine(line);

    private static void DeleteFile(string path)
    {
        try
        {
            if (File.Exists(path)) File.Delete(path);
        }
        catch (IOException)
        {
            // Un archivo que quedó abierto no debe tumbar la prueba.
        }
    }
}
