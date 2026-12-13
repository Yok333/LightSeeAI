// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.IO;
using Microsoft.Data.Sqlite;

namespace LightSeeAI.Catalog;

/// <summary>Una foto guardada en el catálogo, con lo que el usuario marcó.</summary>
public sealed record CatalogPhoto(
    string Path,
    PhotoMetadata Metadata,
    int Rating,
    string Color,
    IReadOnlyList<string> Keywords);

/// <summary>
/// Catálogo en SQLite. Guarda metadatos, estrellas, colores y palabras clave, para
/// que la lista sobreviva al cierre de la app. Un archivo normal, sin servidor.
/// </summary>
public sealed class PhotoCatalog : IDisposable
{
    private const int BatchSize = 256;

    private readonly SqliteConnection _db;
    private readonly object _gate = new();
    private readonly List<Pending> _pending = new();

    public static string DefaultPath { get; } = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LightSeeAI", "catalog.db");

    private static string? _backupFolderOverride;

    /// <summary>Carpeta de copias, al lado del catálogo.</summary>
    public static string BackupFolder => _backupFolderOverride ?? Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LightSeeAI", "backups");

    internal static void UseBackupFolderForTest(string? path) => _backupFolderOverride = path;

    public PhotoCatalog(string? path = null)
    {
        string file = path ?? DefaultPath;

        if (file != ":memory:")
        {
            string? parent = Path.GetDirectoryName(file);
            if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
        }

        _db = new SqliteConnection($"Data Source={file}");
        _db.Open();

        if (file != ":memory:")
        {
            Execute("PRAGMA journal_mode=WAL;");
            Execute("PRAGMA synchronous=NORMAL;");
        }

        Execute("PRAGMA foreign_keys=ON;");
        CreateSchema();
    }

    private void Execute(string sql)
    {
        using var command = _db.CreateCommand();
        command.CommandText = sql;
        command.ExecuteNonQuery();
    }

    private void CreateSchema()
    {
        Execute("""
            CREATE TABLE IF NOT EXISTS meta (
              key TEXT PRIMARY KEY,
              value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS photo (
              id INTEGER PRIMARY KEY,
              path TEXT NOT NULL UNIQUE,
              folder TEXT NOT NULL,
              name TEXT NOT NULL,
              size INTEGER NOT NULL,
              mtime INTEGER NOT NULL,
              width INTEGER NOT NULL DEFAULT 0,
              height INTEGER NOT NULL DEFAULT 0,
              camera TEXT NOT NULL DEFAULT '—',
              lens TEXT NOT NULL DEFAULT '—',
              taken TEXT NOT NULL DEFAULT '—',
              iso TEXT NOT NULL DEFAULT '—',
              aperture TEXT NOT NULL DEFAULT '—',
              exposure TEXT NOT NULL DEFAULT '—',
              focal TEXT NOT NULL DEFAULT '—',
              orientation INTEGER NOT NULL DEFAULT 1,
              rating INTEGER NOT NULL DEFAULT 0,
              color TEXT NOT NULL DEFAULT ''
            );

            -- Un índice por carpeta alcanza: sirve el filtro y el orden por nombre.
            -- La carpeta se compara sin distinguir mayúsculas, así que el índice también.
            CREATE INDEX IF NOT EXISTS photo_folder_nocase
              ON photo(folder COLLATE NOCASE, name COLLATE NOCASE);

            DROP INDEX IF EXISTS photo_folder;
            DROP INDEX IF EXISTS photo_rating;
            DROP INDEX IF EXISTS photo_color;

            CREATE TABLE IF NOT EXISTS keyword (
              id INTEGER PRIMARY KEY,
              name TEXT NOT NULL UNIQUE COLLATE NOCASE
            );

            CREATE TABLE IF NOT EXISTS photo_keyword (
              photo_id INTEGER NOT NULL REFERENCES photo(id) ON DELETE CASCADE,
              keyword_id INTEGER NOT NULL REFERENCES keyword(id) ON DELETE CASCADE,
              PRIMARY KEY (photo_id, keyword_id)
            );
            """);
    }

    // ------------------------------------------------------------------ lectura

    public IReadOnlyDictionary<string, (long Size, long Ticks)> Stamps(string folder)
    {
        folder = Normalize(folder);
        var map = new Dictionary<string, (long, long)>(StringComparer.OrdinalIgnoreCase);

        lock (_gate)
        {
            using var command = _db.CreateCommand();
            command.CommandText = "SELECT path, size, mtime FROM photo WHERE folder = $folder COLLATE NOCASE;";
            command.Parameters.AddWithValue("$folder", folder);

            using var reader = command.ExecuteReader();
            while (reader.Read())
            {
                map[reader.GetString(0)] = (reader.GetInt64(1), reader.GetInt64(2));
            }
        }

        return map;
    }

    /// <summary>Carpeta y filtros; lo comparten la búsqueda y la carga con metadatos.</summary>
    private const string FolderFilter = """
        p.folder = $folder COLLATE NOCASE
          AND ($rating = 0 OR p.rating >= $rating)
          AND ($color = '' OR p.color = $color)
          AND ($keyword = '' OR EXISTS (
                SELECT 1 FROM photo_keyword pk
                JOIN keyword k ON k.id = pk.keyword_id
                WHERE pk.photo_id = p.id AND k.name = $keyword COLLATE NOCASE))
          AND ($text = ''
               OR p.name LIKE $like ESCAPE '\'
               OR EXISTS (
                    SELECT 1 FROM photo_keyword pk
                    JOIN keyword k ON k.id = pk.keyword_id
                    WHERE pk.photo_id = p.id AND k.name LIKE $like ESCAPE '\'))
        """;

    /// <summary>Fotos guardadas de una carpeta, con los filtros aplicados.</summary>
    public IReadOnlyList<CatalogPhoto> LoadFolder(
        string folder, int minRating = 0, string color = "", string keyword = "", string text = "")
    {
        folder = Normalize(folder);

        lock (_gate)
        {
            return ReadPhotosLocked(FolderFilter,
                command => BindFolderFilter(command, folder, minRating, color, keyword, text));
        }
    }

    /// <summary>Rutas de la carpeta que cumplen los filtros, sin cargar metadatos.</summary>
    public IReadOnlyList<string> SearchPaths(
        string folder, int minRating = 0, string color = "", string keyword = "", string text = "")
    {
        folder = Normalize(folder);
        var paths = new List<string>();

        lock (_gate)
        {
            using var command = _db.CreateCommand();
            command.CommandText = $"""
                SELECT p.path FROM photo p
                WHERE {FolderFilter}
                ORDER BY p.name COLLATE NOCASE;
                """;
            BindFolderFilter(command, folder, minRating, color, keyword, text);

            using var reader = command.ExecuteReader();
            while (reader.Read()) paths.Add(reader.GetString(0));
        }

        return paths;
    }

    /// <summary>Fotos guardadas por ruta: solo las que pide la cuadrícula.</summary>
    public IReadOnlyDictionary<string, CatalogPhoto> LoadPhotos(IReadOnlyList<string> paths)
    {
        var found = new Dictionary<string, CatalogPhoto>(paths.Count, StringComparer.OrdinalIgnoreCase);
        if (paths.Count == 0) return found;

        string list = string.Join(", ", paths.Select((_, i) => "$p" + i));

        lock (_gate)
        {
            foreach (var photo in ReadPhotosLocked($"p.path IN ({list})", command =>
                     {
                         for (int i = 0; i < paths.Count; i++) command.Parameters.AddWithValue("$p" + i, paths[i]);
                     }))
            {
                found[photo.Path] = photo;
            }
        }

        return found;
    }

    private static void BindFolderFilter(
        SqliteCommand command, string folder, int minRating, string color, string keyword, string text)
    {
        command.Parameters.AddWithValue("$folder", folder);
        command.Parameters.AddWithValue("$rating", minRating);
        command.Parameters.AddWithValue("$color", color);
        command.Parameters.AddWithValue("$keyword", keyword);
        command.Parameters.AddWithValue("$text", text);
        command.Parameters.AddWithValue("$like", LikeContains(text));
    }

    /// <summary>Patrón «contiene» con % y _ tomados como texto, no como comodines.</summary>
    private static string LikeContains(string text)
        => "%" + text.Replace("\\", "\\\\").Replace("%", "\\%").Replace("_", "\\_") + "%";

    /// <summary>Lee las filas que cumplen una condición, con sus palabras clave.</summary>
    private List<CatalogPhoto> ReadPhotosLocked(string condition, Action<SqliteCommand> bind)
    {
        var keywords = ReadKeywordsLocked(condition, bind);
        var photos = new List<CatalogPhoto>();

        using var command = _db.CreateCommand();
        command.CommandText = $"""
            SELECT p.path, p.camera, p.lens, p.taken, p.iso, p.aperture, p.exposure, p.focal,
                   p.width, p.height, p.orientation, p.rating, p.color
            FROM photo p
            WHERE {condition}
            ORDER BY p.name COLLATE NOCASE;
            """;
        bind(command);

        using var reader = command.ExecuteReader();
        while (reader.Read())
        {
            string path = reader.GetString(0);

            var metadata = new PhotoMetadata(
                reader.GetString(1),
                reader.GetString(2),
                reader.GetString(3),
                reader.GetString(4),
                reader.GetString(5),
                reader.GetString(6),
                reader.GetString(7),
                reader.GetInt32(8),
                reader.GetInt32(9),
                reader.GetInt32(10));

            photos.Add(new CatalogPhoto(
                path,
                metadata,
                reader.GetInt32(11),
                reader.GetString(12),
                keywords.TryGetValue(path, out var list) ? list : Array.Empty<string>()));
        }

        return photos;
    }

    /// <summary>Palabras clave de cada foto que cumple la condición, por ruta.</summary>
    private Dictionary<string, List<string>> ReadKeywordsLocked(string condition, Action<SqliteCommand> bind)
    {
        var map = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);

        using var command = _db.CreateCommand();
        command.CommandText = $"""
            SELECT p.path, k.name
            FROM photo_keyword pk
            JOIN keyword k ON k.id = pk.keyword_id
            JOIN photo p ON p.id = pk.photo_id
            WHERE {condition}
            ORDER BY k.name COLLATE NOCASE;
            """;
        bind(command);

        using var reader = command.ExecuteReader();
        while (reader.Read())
        {
            string path = reader.GetString(0);
            if (!map.TryGetValue(path, out var list))
            {
                list = new List<string>();
                map[path] = list;
            }

            list.Add(reader.GetString(1));
        }

        return map;
    }

    /// <summary>Palabras clave usadas en una carpeta, en orden alfabético.</summary>
    public IReadOnlyList<string> Keywords(string folder)
    {
        folder = Normalize(folder);
        var names = new List<string>();

        lock (_gate)
        {
            using var command = _db.CreateCommand();
            command.CommandText = """
                SELECT DISTINCT k.name
                FROM keyword k
                JOIN photo_keyword pk ON pk.keyword_id = k.id
                JOIN photo p ON p.id = pk.photo_id
                WHERE p.folder = $folder COLLATE NOCASE
                ORDER BY k.name COLLATE NOCASE;
                """;
            command.Parameters.AddWithValue("$folder", folder);

            using var reader = command.ExecuteReader();
            while (reader.Read()) names.Add(reader.GetString(0));
        }

        return names;
    }

    /// <summary>Última carpeta abierta; texto vacío si todavía no hay.</summary>
    public string LastFolder
    {
        get
        {
            lock (_gate)
            {
                using var command = _db.CreateCommand();
                command.CommandText = "SELECT value FROM meta WHERE key = 'last_folder';";
                return command.ExecuteScalar() as string ?? "";
            }
        }
        set
        {
            lock (_gate)
            {
                using var command = _db.CreateCommand();
                command.CommandText = """
                    INSERT INTO meta(key, value) VALUES ('last_folder', $value)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value;
                    """;
                command.Parameters.AddWithValue("$value", value);
                command.ExecuteNonQuery();
            }
        }
    }

    // ------------------------------------------------------------------ escritura

    /// <summary>Deja una foto lista para guardar. Se escribe en tandas.</summary>
    public void Queue(PhotoMetadata metadata, string path)
    {
        if (!TryStat(path, out long size, out long ticks)) return;

        lock (_gate)
        {
            _pending.Add(new Pending(path, FolderOf(path), Path.GetFileName(path), metadata, size, ticks));
            if (_pending.Count >= BatchSize) FlushLocked();
        }
    }

    public int Flush()
    {
        lock (_gate)
        {
            return FlushLocked();
        }
    }

    private int FlushLocked()
    {
        if (_pending.Count == 0) return 0;

        using var transaction = _db.BeginTransaction();

        foreach (var row in _pending)
        {
            using var command = _db.CreateCommand();
            command.Transaction = transaction;
            command.CommandText = """
                INSERT INTO photo(path, folder, name, size, mtime, width, height, camera, lens,
                                  taken, iso, aperture, exposure, focal, orientation)
                VALUES ($path, $folder, $name, $size, $mtime, $width, $height, $camera, $lens,
                        $taken, $iso, $aperture, $exposure, $focal, $orientation)
                ON CONFLICT(path) DO UPDATE SET
                  folder = excluded.folder,
                  name = excluded.name,
                  size = excluded.size,
                  mtime = excluded.mtime,
                  width = excluded.width,
                  height = excluded.height,
                  camera = excluded.camera,
                  lens = excluded.lens,
                  taken = excluded.taken,
                  iso = excluded.iso,
                  aperture = excluded.aperture,
                  exposure = excluded.exposure,
                  focal = excluded.focal,
                  orientation = excluded.orientation;
                """;

            command.Parameters.AddWithValue("$path", row.Path);
            command.Parameters.AddWithValue("$folder", row.Folder);
            command.Parameters.AddWithValue("$name", row.Name);
            command.Parameters.AddWithValue("$size", row.Size);
            command.Parameters.AddWithValue("$mtime", row.Ticks);
            command.Parameters.AddWithValue("$width", row.Metadata.Width);
            command.Parameters.AddWithValue("$height", row.Metadata.Height);
            command.Parameters.AddWithValue("$camera", row.Metadata.Camera);
            command.Parameters.AddWithValue("$lens", row.Metadata.Lens);
            command.Parameters.AddWithValue("$taken", row.Metadata.Taken);
            command.Parameters.AddWithValue("$iso", row.Metadata.Iso);
            command.Parameters.AddWithValue("$aperture", row.Metadata.Aperture);
            command.Parameters.AddWithValue("$exposure", row.Metadata.Exposure);
            command.Parameters.AddWithValue("$focal", row.Metadata.Focal);
            command.Parameters.AddWithValue("$orientation", row.Metadata.Orientation);
            command.ExecuteNonQuery();
        }

        transaction.Commit();

        int count = _pending.Count;
        _pending.Clear();
        return count;
    }

    /// <summary>Guarda las estrellas y el color de una foto en una sola escritura.</summary>
    public void SaveMarks(string path, int rating, string color)
        => SaveMarksMany(new[] { (path, rating, color) });

    /// <summary>Guarda estrellas y color de muchas fotos en una sola transacción.</summary>
    public void SaveMarksMany(IReadOnlyList<(string Path, int Rating, string Color)> rows)
    {
        if (rows.Count == 0) return;

        lock (_gate)
        {
            using var transaction = _db.BeginTransaction();

            foreach (var (path, rating, color) in rows)
            {
                if (!EnsureRowLocked(path, transaction)) continue;

                using var command = _db.CreateCommand();
                command.Transaction = transaction;
                command.CommandText = "UPDATE photo SET rating = $rating, color = $color WHERE path = $path;";
                command.Parameters.AddWithValue("$rating", Math.Clamp(rating, 0, 5));
                command.Parameters.AddWithValue("$color", color);
                command.Parameters.AddWithValue("$path", path);
                command.ExecuteNonQuery();
            }

            transaction.Commit();
        }
    }

    /// <summary>Cambia la ruta de una foto en el catálogo, después de renombrarla en el disco.</summary>
    public void MovePaths(IReadOnlyList<(string Old, string New)> rows)
    {
        if (rows.Count == 0) return;

        lock (_gate)
        {
            using var transaction = _db.BeginTransaction();

            foreach (var (oldPath, newPath) in rows)
            {
                using var command = _db.CreateCommand();
                command.Transaction = transaction;
                command.CommandText = "UPDATE photo SET path = $new WHERE path = $old;";
                command.Parameters.AddWithValue("$new", newPath);
                command.Parameters.AddWithValue("$old", oldPath);
                command.ExecuteNonQuery();
            }

            transaction.Commit();
        }
    }

    /// <summary>Reemplaza las palabras clave de muchas fotos en una sola transacción.</summary>
    public void SaveKeywordsMany(IReadOnlyList<(string Path, IReadOnlyList<string> Keywords)> rows)
    {
        if (rows.Count == 0) return;

        lock (_gate)
        {
            using var transaction = _db.BeginTransaction();

            foreach (var (path, keywords) in rows)
            {
                if (!EnsureRowLocked(path, transaction)) continue;
                SetKeywordsLocked(transaction, path, keywords);
            }

            transaction.Commit();
        }
    }

    /// <summary>Reemplaza todas las palabras clave de una foto.</summary>
    public void SaveKeywords(string path, IReadOnlyList<string> keywords)
    {
        lock (_gate)
        {
            if (!EnsureRowLocked(path)) return;

            using var transaction = _db.BeginTransaction();
            SetKeywordsLocked(transaction, path, keywords);
            transaction.Commit();
        }
    }

    /// <summary>Reemplaza las palabras clave dentro de una transacción ya abierta.</summary>
    private void SetKeywordsLocked(SqliteTransaction transaction, string path, IReadOnlyList<string> keywords)
    {
        using (var delete = _db.CreateCommand())
        {
            delete.Transaction = transaction;
            delete.CommandText = "DELETE FROM photo_keyword WHERE photo_id = (SELECT id FROM photo WHERE path = $path);";
            delete.Parameters.AddWithValue("$path", path);
            delete.ExecuteNonQuery();
        }

        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        foreach (string raw in keywords)
        {
            string name = raw.Trim();
            if (name.Length == 0 || !seen.Add(name)) continue;

            using var insert = _db.CreateCommand();
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO keyword(name) VALUES ($name) ON CONFLICT(name) DO NOTHING;
                INSERT INTO photo_keyword(photo_id, keyword_id)
                SELECT p.id, k.id FROM photo p, keyword k
                WHERE p.path = $path AND k.name = $name COLLATE NOCASE;
                """;
            insert.Parameters.AddWithValue("$name", name);
            insert.Parameters.AddWithValue("$path", path);
            insert.ExecuteNonQuery();
        }
    }

    /// <summary>
    /// Lee los .xmp de una carpeta y copia al catálogo lo que difiera.
    /// Si el archivo dice otra cosa, gana el archivo. Devuelve las fotos cambiadas.
    /// </summary>
    public int ImportSidecars(string folder)
    {
        folder = Normalize(folder);
        var found = new List<(string Path, XmpMarks Marks)>();

        try
        {
            foreach (string sidecar in Directory.EnumerateFiles(folder, "*.xmp"))
            {
                string photo = sidecar[..^4];
                if (XmpSidecar.Read(photo) is not { } marks) continue;

                // Un archivo sin marcas no tiene nada que devolver.
                if (marks.Rating == 0 && marks.Color.Length == 0 && marks.Keywords.Count == 0) continue;

                found.Add((photo, marks));
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            return 0;
        }

        if (found.Count == 0) return 0;

        // Se compara contra lo guardado; en tandas, para no pasar el límite de SQLite.
        var stored = new Dictionary<string, CatalogPhoto>(StringComparer.OrdinalIgnoreCase);
        for (int i = 0; i < found.Count; i += 500)
        {
            var chunk = found.Skip(i).Take(500).Select(entry => entry.Path).ToList();
            foreach (var pair in LoadPhotos(chunk)) stored[pair.Key] = pair.Value;
        }

        var changed = found.Where(entry =>
        {
            if (!stored.TryGetValue(entry.Path, out var row)) return true;

            return row.Rating != entry.Marks.Rating ||
                   row.Color != entry.Marks.Color ||
                   !SameKeywords(row.Keywords, entry.Marks.Keywords);
        }).ToList();

        if (changed.Count == 0) return 0;

        SaveMarksMany(changed.Select(entry => (entry.Path, entry.Marks.Rating, entry.Marks.Color)).ToList());
        SaveKeywordsMany(changed.Select(entry => (entry.Path, entry.Marks.Keywords)).ToList());

        return changed.Count;
    }

    /// <summary>Mismas palabras clave, sin importar el orden ni las mayúsculas.</summary>
    private static bool SameKeywords(IReadOnlyList<string> a, IReadOnlyList<string> b)
        => a.Count == b.Count &&
           a.All(name => b.Any(other => string.Equals(name, other, StringComparison.OrdinalIgnoreCase)));

    /// <summary>
    /// Borra las filas de la carpeta que ya no están en la lista del disco.
    /// No pregunta archivo por archivo: compara contra la lista que ya se leyó.
    /// Devuelve las rutas que se quitaron.
    /// </summary>
    public IReadOnlyList<string> PruneMissing(string folder, IReadOnlyCollection<string> present)
    {
        folder = Normalize(folder);
        var keep = new HashSet<string>(present, StringComparer.OrdinalIgnoreCase);
        var missing = new List<string>();

        lock (_gate)
        {
            using (var command = _db.CreateCommand())
            {
                command.CommandText = "SELECT path FROM photo WHERE folder = $folder COLLATE NOCASE;";
                command.Parameters.AddWithValue("$folder", folder);

                using var reader = command.ExecuteReader();
                while (reader.Read())
                {
                    string path = reader.GetString(0);
                    if (!keep.Contains(path)) missing.Add(path);
                }
            }

            if (missing.Count == 0) return missing;

            using var transaction = _db.BeginTransaction();

            foreach (string path in missing)
            {
                using var delete = _db.CreateCommand();
                delete.Transaction = transaction;
                delete.CommandText = "DELETE FROM photo WHERE path = $path;";
                delete.Parameters.AddWithValue("$path", path);
                delete.ExecuteNonQuery();
            }

            using (var clean = _db.CreateCommand())
            {
                clean.Transaction = transaction;
                clean.CommandText = "DELETE FROM keyword WHERE id NOT IN (SELECT keyword_id FROM photo_keyword);";
                clean.ExecuteNonQuery();
            }

            transaction.Commit();
            return missing;
        }
    }

    // ------------------------------------------------------------- salud

    /// <summary>
    /// Copia el catálogo a un archivo nuevo, con todo lo que hay en el diario.
    /// Devuelve la ruta escrita.
    /// </summary>
    public string Backup()
    {
        Directory.CreateDirectory(BackupFolder);

        string stamp = DateTime.Now.ToString("yyyyMMdd-HHmmss");
        string target = Path.Combine(BackupFolder, $"catalog-{stamp}.db");

        for (int i = 1; File.Exists(target); i++)
        {
            target = Path.Combine(BackupFolder, $"catalog-{stamp}-{i}.db");
        }

        lock (_gate)
        {
            using var command = _db.CreateCommand();
            command.CommandText = "VACUUM INTO $path;";
            command.Parameters.AddWithValue("$path", target);
            command.ExecuteNonQuery();
        }

        TrimBackups(10);
        return target;
    }

    /// <summary>Hace una copia si la última tiene más tiempo que <paramref name="age"/>.</summary>
    public string? BackupIfDue(TimeSpan age)
    {
        var newest = NewestBackup();
        if (newest is not null && DateTime.UtcNow - newest.LastWriteTimeUtc < age) return null;

        return Backup();
    }

    /// <summary>Revisa el catálogo. Devuelve si está sano y el detalle.</summary>
    public (bool Ok, string Detail) CheckIntegrity(bool full = false)
    {
        lock (_gate)
        {
            using var command = _db.CreateCommand();
            command.CommandText = full ? "PRAGMA integrity_check;" : "PRAGMA quick_check;";

            var messages = new List<string>();

            using var reader = command.ExecuteReader();
            while (reader.Read()) messages.Add(reader.GetString(0));

            bool ok = messages.Count == 1 && messages[0] == "ok";
            return (ok, messages.Count == 0 ? "sin respuesta" : string.Join("; ", messages));
        }
    }

    private static FileInfo? NewestBackup()
    {
        try
        {
            var folder = new DirectoryInfo(BackupFolder);
            if (!folder.Exists) return null;

            return folder.GetFiles("catalog-*.db")
                .OrderByDescending(file => file.LastWriteTimeUtc)
                .FirstOrDefault();
        }
        catch
        {
            return null;
        }
    }

    /// <summary>Deja solo las copias más nuevas.</summary>
    private static void TrimBackups(int keep)
    {
        try
        {
            var old = new DirectoryInfo(BackupFolder)
                .GetFiles("catalog-*.db")
                .OrderByDescending(file => file.LastWriteTimeUtc)
                .Skip(keep);

            foreach (var file in old) file.Delete();
        }
        catch
        {
            // Una copia que no se puede borrar no cambia el resultado.
        }
    }

    public void Dispose()
    {
        lock (_gate)
        {
            FlushLocked();
            _db.Dispose();
        }
    }

    /// <summary>Crea la fila si la foto todavía no se indexó, para no perder la marca.</summary>
    private bool EnsureRowLocked(string path, SqliteTransaction? transaction = null)
    {
        if (!TryStat(path, out long size, out long ticks)) return false;

        using var command = _db.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            INSERT INTO photo(path, folder, name, size, mtime)
            VALUES ($path, $folder, $name, $size, $mtime)
            ON CONFLICT(path) DO NOTHING;
            """;
        command.Parameters.AddWithValue("$path", path);
        command.Parameters.AddWithValue("$folder", FolderOf(path));
        command.Parameters.AddWithValue("$name", Path.GetFileName(path));
        command.Parameters.AddWithValue("$size", size);
        command.Parameters.AddWithValue("$mtime", ticks);
        command.ExecuteNonQuery();

        return true;
    }

    /// <summary>Tamaño y fecha de modificación; false si el archivo no se puede leer.</summary>
    private static bool TryStat(string path, out long size, out long ticks)
    {
        try
        {
            var info = new FileInfo(path);
            size = info.Length;
            ticks = info.LastWriteTimeUtc.Ticks;
            return true;
        }
        catch
        {
            size = 0;
            ticks = 0;
            return false;
        }
    }

    private static string FolderOf(string path)
        => Normalize(Path.GetDirectoryName(path) ?? "");

    /// <summary>Ruta completa y sin barra final, para que «C:\fotos» y «C:\fotos\» coincidan.</summary>
    private static string Normalize(string folder)
    {
        if (folder.Length == 0) return folder;

        string full = Path.GetFullPath(folder);
        return full.Length > 3
            ? full.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar)
            : full;
    }

    private readonly record struct Pending(
        string Path, string Folder, string Name, PhotoMetadata Metadata, long Size, long Ticks);
}
