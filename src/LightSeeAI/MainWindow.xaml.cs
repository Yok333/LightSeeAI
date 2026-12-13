// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using LightSeeAI.Ai;
using LightSeeAI.Catalog;
using LightSeeAI.Imaging;
using Microsoft.Win32;

namespace LightSeeAI;

public partial class MainWindow : Window
{
    private const double TileSlot = 176;

    /// <summary>Todas las rutas de la carpeta, en orden. Solo texto.</summary>
    private readonly List<string> _allPaths = new();

    /// <summary>Tamaño y fecha que trae el listado de la carpeta, sin volver a preguntar.</summary>
    private Dictionary<string, (long Size, long Ticks)> _disk = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Rutas visibles: todas, o solo las que pasan el filtro.</summary>
    private IReadOnlyList<string> _paths = Array.Empty<string>();

    private readonly List<PhotoRow> _rows = new();

    /// <summary>Fichas vivas: las de las filas visibles y la foto seleccionada.</summary>
    private readonly Dictionary<string, PhotoItem> _items = new();
    private readonly DispatcherTimer _resizeTimer;
    private readonly DispatcherTimer _visibleTimer;
    private readonly DispatcherTimer _searchTimer;

    /// <summary>Miniaturas que están cargadas ahora mismo (solo filas visibles).</summary>
    private readonly HashSet<PhotoItem> _loaded = new();

    private string? _folder;
    private string? _currentPath;
    private PhotoItem? _selected;
    private int _selectedIndex = -1;

    /// <summary>Rutas seleccionadas; una o muchas. Solo texto, para no tener 50 000 fichas vivas.</summary>
    private readonly HashSet<string> _selection = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Ruta donde empezó la selección, para el clic con Mayúsculas.</summary>
    private string? _anchor;

    /// <summary>Últimas etiquetas sugeridas por la IA, listas para sumar.</summary>
    private List<string> _suggestions = new();

    /// <summary>Cambios de marcas para deshacer, del más viejo al más nuevo.</summary>
    private readonly List<IReadOnlyList<(Snapshot Before, Snapshot After)>> _undo = new();

    private Task _writes = Task.CompletedTask;

    /// <summary>Fotos que estaban en el catálogo y ya no están en la carpeta.</summary>
    private List<string> _missing = new();

    /// <summary>Ajustes de revelado de la foto abierta.</summary>
    private DevelopSettings _develop = DevelopSettings.Default;

    /// <summary>Ajustes copiados de otra foto, listos para pegar.</summary>
    private DevelopSettings? _developClipboard;

    /// <summary>Copia chica para la vista previa; el original queda a salvo.</summary>
    private BitmapSource? _developBase;

    private bool _developReady;
    private bool _developDirty;
    private readonly DispatcherTimer _developTimer;
    private readonly DispatcherTimer _developSaveTimer;
    private CancellationTokenSource? _indexCts;
    private Task _indexing = Task.CompletedTask;
    private double _readMs;
    private double _stampsMs;
    private double _indexMs;

    /// <summary>Indexado en curso, para esperarlo desde las pruebas.</summary>
    internal Task Indexing => _indexing;

    /// <summary>Para las pruebas: retrasa la lectura de una carpeta.</summary>
    internal Func<string, Task>? ReadFolderDelayForTest { get; set; }

    /// <summary>Tiempos de las fases del arranque, para las pruebas.</summary>
    internal string Timings => string.Format(
        "leer carpeta {0:F0} ms · revisar catálogo {1:F0} ms · indexar {2:F0} ms",
        _readMs, _stampsMs, _indexMs);

    /// <summary>Visor de la ventana, para las pruebas sin pantalla.</summary>
    internal Controls.PhotoViewer ViewerControl => Viewer;

    /// <summary>Todo el texto de la barra de estado, para las pruebas sin pantalla.</summary>
    internal string StatusLine => string.Join("   ",
        FileNameText.Text, CameraText.Text, ExifText.Text, SizeText.Text);

    private LoadResult? _current;
    private bool _busy;
    private bool _live;
    private bool _gridMode = true;
    private int _columns;
    private int _done;
    private int _cacheHits;
    private int _failed;
    private double _indexSeconds;
    private int _version;
    private ScrollViewer? _scrollViewer;

    private readonly object _catalogGate = new();
    private PhotoCatalog? _catalog;
    private string? _catalogPath;
    private int _minRating;
    private string _colorFilter = "";
    private string _keywordFilter = "";
    private string _search = "";
    private bool _filtersReady;
    private bool _languageReady;

    public MainWindow()
    {
        InitializeComponent();

        _resizeTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(140) };
        _resizeTimer.Tick += (_, _) =>
        {
            _resizeTimer.Stop();
            RebuildRows();
        };

        // Al desplazarse, se cargan solo las filas visibles y se sueltan las demás.
        _visibleTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(45) };
        _visibleTimer.Tick += (_, _) =>
        {
            _visibleTimer.Stop();
            UpdateVisibleThumbs();
        };

        // La búsqueda espera 200 ms desde la última tecla, para no filtrar en cada una.
        _searchTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) };
        _searchTimer.Tick += (_, _) =>
        {
            _searchTimer.Stop();
            _search = SearchBox.Text.Trim();
            ApplyFilter();
        };

        // La vista previa se dibuja un momento después del último movimiento del control.
        _developTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(40) };
        _developTimer.Tick += (_, _) =>
        {
            _developTimer.Stop();
            RenderDevelop();
        };

        // Y los ajustes se guardan cuando el usuario deja de mover.
        _developSaveTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(500) };
        _developSaveTimer.Tick += (_, _) =>
        {
            _developSaveTimer.Stop();
            SaveDevelop();
        };

        GridList.AddHandler(ScrollViewer.ScrollChangedEvent,
            new ScrollChangedEventHandler((_, _) => ScheduleVisibleUpdate()), true);

        Viewer.ViewChanged += (_, _) => UpdateZoomLabel();
        Loaded += (_, _) =>
        {
            Viewer.FitToView();
            StartCatalogMaintenance();
        };
        PreviewKeyDown += OnPreviewKeyDown;

        // Al cerrar, se corta el indexado y se guarda lo que falta.
        Closed += (_, _) =>
        {
            CancelIndex();
            SaveDevelop();
            _catalog?.Flush();

            try
            {
                _writes.Wait(TimeSpan.FromSeconds(5));
            }
            catch
            {
                // Si no termina, el catálogo ya tiene la marca principal.
            }
        };

        SetLanguageBox();
        PopulateFilters();
    }

    /// <summary>Marca el idioma actual en el selector, sin disparar el cambio.</summary>
    private void SetLanguageBox()
    {
        _languageReady = false;
        LanguageBox.SelectedIndex = Localization.Current.Language switch
        {
            UiLanguage.Spanish => 1,
            UiLanguage.Swedish => 2,
            _ => 0,
        };
        _languageReady = true;
    }

    private void OnLanguageChanged(object sender, SelectionChangedEventArgs e)
    {
        if (!_languageReady) return;

        Localization.Current.SetLanguage(LanguageBox.SelectedIndex switch
        {
            1 => UiLanguage.Spanish,
            2 => UiLanguage.Swedish,
            _ => UiLanguage.English,
        });

        // Los textos de XAML se actualizan solos; estos los escribe el código.
        PopulateFilters();
        ShowMissing();
        UpdateGridHint();
        UpdateStatus();
        UpdateDevelopLabels();
        DevelopNote.Text = L.Get("DevelopNoteDefault");
    }

    /// <summary>Catálogo SQLite compartido por la ventana.</summary>
    private PhotoCatalog CatalogDb
    {
        get
        {
            lock (_catalogGate)
            {
                return _catalog ??= new PhotoCatalog(_catalogPath);
            }
        }
    }

    /// <summary>Usa otra base; las pruebas usan una en memoria.</summary>
    internal void UseCatalogForTest(string path)
    {
        lock (_catalogGate)
        {
            _catalog?.Dispose();
            _catalog = null;
            _catalogPath = path;
        }
    }

    /// <summary>Reabre la última carpeta usada, si todavía existe.</summary>
    public void RestoreLastFolder()
    {
        string last = CatalogDb.LastFolder;
        if (last.Length > 0 && Directory.Exists(last))
        {
            _ = OpenFolderAsync(last);
        }
    }

    // ---------------------------------------------------------------- carpeta

    private async void OnOpenFolderClick(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFolderDialog { Title = L.Get("OpenFolderTitle") };
        if (dialog.ShowDialog(this) == true)
        {
            await OpenFolderAsync(dialog.FolderName);
        }
    }

    public async Task OpenFolderAsync(string folder)
    {
        SaveDevelop();

        if (!Directory.Exists(folder))
        {
            MessageBox.Show(this, L.Format("Msg_NoFolder", folder), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Warning);
            return;
        }

        CancelIndex();
        _live = true;
        _folder = folder;

        ReleaseRows();
        _rows.Clear();
        _items.Clear();
        _loaded.Clear();
        _allPaths.Clear();
        _paths = Array.Empty<string>();

        // Si se abre otra carpeta mientras se lee esta, gana la última.
        int version = ++_version;

        _done = _cacheHits = _failed = 0;
        _indexSeconds = 0;
        _undo.Clear();
        Select(null);

        try
        {
            var read = Stopwatch.StartNew();
            var delay = ReadFolderDelayForTest;
            var found = await Task.Run(async () =>
            {
                if (delay is not null) await delay(folder);
                return ReadFolder(folder, prune: true);
            });
            read.Stop();

            // Si se abrió otra carpeta mientras se leía esta, gana la última.
            if (version != _version) return;

            _readMs = read.Elapsed.TotalMilliseconds;
            _disk = found.Disk;
            _missing = found.Missing;
            _allPaths.AddRange(found.Paths);
        }
        catch (Exception ex)
        {
            if (version == _version)
            {
                                    MessageBox.Show(this, L.Format("Msg_ReadFolder", ex.Message), "LightSeeAI",
                    MessageBoxButton.OK, MessageBoxImage.Error);
            }

            return;
        }

        CatalogDb.LastFolder = folder;
        PopulateFilters();
        SetMode(grid: true);
        ShowMissing();
        ApplyFilter();

        if (_allPaths.Count == 0)
        {
            MessageBox.Show(this, L.Get("Msg_NoPhotos"), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        _indexing = StartIndex();
    }

    private async Task StartIndex()
    {
        if (_folder is null || _allPaths.Count == 0) return;

        string folder = _folder;
        var all = _allPaths.ToList();
        var check = Stopwatch.StartNew();

        // Lo que ya está guardado, sin cambios y con miniatura, no se vuelve a leer.
        // La revisión va fuera del hilo de la ventana: son 50 000 preguntas al disco.
        var (todo, doneCount) = await Task.Run(() =>
        {
            var stamps = CatalogDb.Stamps(folder);
            var pending = all.Where(path => !IsFresh(path, stamps)).ToList();
            return (pending, all.Count - pending.Count);
        });

        check.Stop();
        _stampsMs = check.Elapsed.TotalMilliseconds;
        _done = doneCount;
        _cacheHits = 0;
        _failed = 0;

        var cts = new CancellationTokenSource();
        _indexCts = cts;
        var watch = Stopwatch.StartNew();

        ProgressArea.Visibility = Visibility.Visible;
        CancelButton.IsEnabled = true;
        IndexBar.Maximum = _allPaths.Count;
        IndexBar.Value = _done;
        ProgressText.Text = L.Format("Indexing", _done, _allPaths.Count);

        int version = _version;

        try
        {
            await FolderIndexer.RunAsync(todo, (path, result, error) =>
            {
                if (_live)
                {
                    Dispatcher.BeginInvoke(() => ApplyThumb(path, result, error, version));
                }
                else
                {
                    ApplyThumb(path, result, error, version);
                }
            }, cts.Token);
        }
        catch (OperationCanceledException)
        {
            // El usuario canceló o abrió otra carpeta.
        }
        catch (Exception ex)
        {
            // Un error de disco o del catálogo no debe tumbar la ventana.
            Debug.WriteLine(ex);
        }
        finally
        {
            if (ReferenceEquals(_indexCts, cts))
            {
                // Los avisos pendientes del despachador corren antes de cerrar la cuenta.
                await Dispatcher.Yield(DispatcherPriority.Background);

                _indexCts = null;
                watch.Stop();
                _indexMs = watch.Elapsed.TotalMilliseconds;
                _indexSeconds = watch.Elapsed.TotalSeconds;
                ProgressArea.Visibility = Visibility.Collapsed;
                CatalogDb.Flush();
                UpdateStatus();
                UpdateVisibleThumbs();

                // Después de importar, se revisa el tope de la caché sin frenar la ventana.
                _ = Task.Run(() => ThumbnailCache.CleanupIfDue(TimeSpan.FromMinutes(30)));
            }

            cts.Dispose();
        }
    }

    /// <summary>
    /// Rutas de la carpeta en disco, con su tamaño y fecha. Antes borra del catálogo
    /// lo que ya no está. Se arma en un hilo de trabajo, así que no toca campos vivos.
    /// </summary>
    private (List<string> Paths, Dictionary<string, (long Size, long Ticks)> Disk, List<string> Missing) ReadFolder(
        string folder, bool prune)
    {
        var paths = new List<string>();
        var disk = new Dictionary<string, (long Size, long Ticks)>(StringComparer.OrdinalIgnoreCase);
        var missing = new List<string>();

        // El listado ya trae tamaño y fecha: no hace falta preguntar por cada archivo.
        foreach (var file in new DirectoryInfo(folder).EnumerateFiles())
        {
            if (!FolderIndexer.IsSupported(file.Name)) continue;

            paths.Add(file.FullName);
            disk[file.FullName] = (file.Length, file.LastWriteTimeUtc.Ticks);
        }

        paths.Sort((a, b) => string.Compare(
            Path.GetFileName(a), Path.GetFileName(b), StringComparison.OrdinalIgnoreCase));

        // Se compara con la lista del disco, sin preguntar foto por foto.
        if (prune)
        {
            missing.AddRange(CatalogDb.PruneMissing(folder, paths));

            // El .xmp es la red de seguridad: si dice otra cosa, manda el archivo.
            CatalogDb.ImportSidecars(folder);
        }

        return (paths, disk, missing);
    }

    /// <summary>Ficha de una foto; si ya está viva, se devuelve la misma.</summary>
    private PhotoItem ItemFrom(string path, IReadOnlyDictionary<string, CatalogPhoto> stored)
    {
        if (_items.TryGetValue(path, out var item)) return item;

        item = new PhotoItem(path);
        if (stored.TryGetValue(path, out var saved)) ApplyStored(item, saved);

        _items[path] = item;
        return item;
    }

    /// <summary>Ficha de una foto con lo que tiene guardado el catálogo.</summary>
    private PhotoItem ItemFor(string path)
        => ItemFrom(path, CatalogDb.LoadPhotos(new[] { path }));

    private static void ApplyStored(PhotoItem item, CatalogPhoto row)
    {
        item.Metadata = row.Metadata;
        item.Rating = row.Rating;
        item.Color = row.Color;
        item.Keywords = row.Keywords;
        item.State = ThumbState.Ready;
    }

    /// <summary>Arma las fichas de una fila con una sola consulta al catálogo.</summary>
    private IReadOnlyList<PhotoItem> LoadRow(PhotoRow row)
    {
        var paths = new string[row.Count];
        for (int i = 0; i < row.Count; i++) paths[i] = _paths[row.Start + i];

        var stored = CatalogDb.LoadPhotos(paths);
        var items = new PhotoItem[row.Count];

        for (int i = 0; i < row.Count; i++)
        {
            var item = ItemFrom(paths[i], stored);

            item.Index = row.Start + i;
            item.IsSelected = _selection.Contains(item.Path);
            if (item.LoadThumb()) _loaded.Add(item);
            items[i] = item;
        }

        return items;
    }

    /// <summary>Suelta las fichas de una fila que salió de pantalla.</summary>
    private void ReleaseRow(PhotoRow row)
    {
        if (!row.Loaded) return;

        foreach (var item in row.Items)
        {
            if (ReferenceEquals(item, _selected)) continue;

            item.ReleaseThumb();
            _loaded.Remove(item);
            _items.Remove(item.Path);
        }

        row.Detach();
    }

    private void ReleaseRows()
    {
        foreach (var row in _rows) ReleaseRow(row);
    }

    private bool IsFresh(string path, IReadOnlyDictionary<string, (long Size, long Ticks)> stamps)
    {
        if (!stamps.TryGetValue(path, out var stamp)) return false;
        if (!_disk.TryGetValue(path, out var disk)) return false;

        return disk.Size == stamp.Size &&
               disk.Ticks == stamp.Ticks &&
               ThumbnailCache.Exists(path);
    }

    private void ApplyThumb(string path, ThumbResult? result, Exception? error, int version)
    {
        // Una carpeta nueva invalidó este trabajo.
        if (version != _version) return;

        _done++;

        // Solo se toca la ficha si su fila está en pantalla.
        _items.TryGetValue(path, out var item);

        if (error is not null || result is null)
        {
            if (item is not null) item.State = ThumbState.Failed;
            _failed++;
        }
        else
        {
            if (item is not null)
            {
                item.Metadata = result.Metadata;
                item.State = result.Ready ? ThumbState.Ready : ThumbState.Failed;
                if (item.LoadThumb()) _loaded.Add(item);
            }

            if (!result.Ready) _failed++;
            if (result.FromCache) _cacheHits++;

            CatalogDb.Queue(result.Metadata, path);
        }

        if (!_live) return;

        IndexBar.Value = _done;
        ProgressText.Text = L.Format("Indexing", _done, _allPaths.Count);

        if (ReferenceEquals(item, _selected))
        {
            UpdateStatus();
        }
    }

    private void OnCancelClick(object sender, RoutedEventArgs e)
    {
        CancelIndex();
        ProgressText.Text = L.Get("Canceling");
        CancelButton.IsEnabled = false;
    }

    private void CancelIndex()
    {
        try
        {
            _indexCts?.Cancel();
        }
        catch (ObjectDisposedException)
        {
            // Ya terminó.
        }
    }

    // ------------------------------------------------------------- cuadrícula

    private void OnGridSizeChanged(object sender, SizeChangedEventArgs e)
    {
        _resizeTimer.Stop();
        _resizeTimer.Start();
    }

    private void RebuildRows()
    {
        double width = GridList.ActualWidth > 0 ? GridList.ActualWidth : 1200;
        int columns = Math.Max(1, (int)((width - 22) / TileSlot));

        if (columns == _columns && _rows.Count > 0) return;
        _columns = columns;

        ReleaseRows();
        GridList.ItemsSource = null;
        _rows.Clear();

        // Cada fila guarda solo su posición; las fichas se arman al entrar en pantalla.
        for (int i = 0; i < _paths.Count; i += columns)
        {
            _rows.Add(new PhotoRow(i, Math.Min(columns, _paths.Count - i)) { Loader = LoadRow });
        }

        GridList.ItemsSource = _rows;

        UpdateGridHint();
        ScheduleVisibleUpdate();
    }

    private static ScrollViewer? FindScrollViewer(DependencyObject root)
    {
        if (root is ScrollViewer viewer) return viewer;

        int count = VisualTreeHelper.GetChildrenCount(root);
        for (int i = 0; i < count; i++)
        {
            var found = FindScrollViewer(VisualTreeHelper.GetChild(root, i));
            if (found is not null) return found;
        }

        return null;
    }

    private void ScheduleVisibleUpdate()
    {
        _visibleTimer.Stop();
        _visibleTimer.Start();
    }

    /// <summary>
    /// Deja en memoria las miniaturas de las filas visibles (con una fila de margen)
    /// y suelta las que salieron de pantalla. Así la memoria no depende del total.
    /// </summary>
    private void UpdateVisibleThumbs()
    {
        if (!_gridMode || _paths.Count == 0 || _columns <= 0) return;

        _scrollViewer ??= FindScrollViewer(GridList);
        if (_scrollViewer is null) return;

        double viewport = _scrollViewer.ViewportHeight > 0 ? _scrollViewer.ViewportHeight : 8;
        double offset = _scrollViewer.VerticalOffset;

        int firstRow = Math.Max(0, (int)Math.Floor(offset) - 1);
        int lastRow = Math.Min(_rows.Count - 1, (int)Math.Ceiling(offset + viewport) + 1);
        if (lastRow < firstRow) return;

        // Solo viven las fichas de estas filas. Las demás se sueltan.
        for (int i = 0; i < _rows.Count; i++)
        {
            if (i < firstRow || i > lastRow) ReleaseRow(_rows[i]);
        }

        for (int i = firstRow; i <= lastRow; i++)
        {
            var row = _rows[i];
            if (!row.Loaded) row.Attach(LoadRow(row));
        }
    }

    /// <summary>Aviso de fotos que estaban en el catálogo y ya no están.</summary>
    private void ShowMissing()
    {
        if (_missing.Count == 0)
        {
            MissingBar.Visibility = Visibility.Collapsed;
            MissingText.Text = "";
            MissingText.ToolTip = null;
            return;
        }

        MissingBar.Visibility = Visibility.Visible;
        MissingText.Text = _missing.Count == 1
            ? L.Get("MissingGoneOne")
            : L.Format("MissingGoneMany", _missing.Count);

        var names = _missing.Take(30).Select(Path.GetFileName).ToList();
        if (_missing.Count > 30) names.Add(L.Format("MoreNames", _missing.Count - 30));
        MissingText.ToolTip = string.Join("\n", names);
    }

    private void OnMissingCloseClick(object sender, RoutedEventArgs e)
        => MissingBar.Visibility = Visibility.Collapsed;

    private void UpdateGridHint()
    {
        GridHint.Visibility = _gridMode && _paths.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
        GridHint.Text = _folder is null
            ? L.Get("GridHint")
            : _allPaths.Count == 0
                ? L.Get("HintNoPhotos")
                : L.Get("HintFiltered");
    }

    private void OnTileMouseDown(object sender, MouseButtonEventArgs e)
    {
        if (sender is not FrameworkElement element || element.DataContext is not PhotoItem photo)
        {
            return;
        }

        if ((Keyboard.Modifiers & ModifierKeys.Shift) != 0) SelectRange(photo);
        else if ((Keyboard.Modifiers & ModifierKeys.Control) != 0) Toggle(photo);
        else Select(photo);

        // Después de tocar una ficha, las teclas vuelven a la cuadrícula.
        GridList.Focus();

        e.Handled = true;

        if (e.ClickCount == 2)
        {
            _ = OpenAsync(photo.Path);
        }
    }

    private void OnStarsMouseDown(object sender, MouseButtonEventArgs e)
    {
        if (sender is not FrameworkElement element || element.DataContext is not PhotoItem photo) return;

        if (!_selection.Contains(photo.Path)) Select(photo);

        double width = element.ActualWidth;
        if (width > 0)
        {
            int star = Math.Clamp((int)(e.GetPosition(element).X / (width / 5)) + 1, 1, 5);
            RateSelection(photo.Rating == star ? 0 : star);
        }

        e.Handled = true;
    }

    private void OnColorStripMouseDown(object sender, MouseButtonEventArgs e)
    {
        if (sender is not FrameworkElement element || element.DataContext is not PhotoItem photo) return;

        if (!_selection.Contains(photo.Path)) Select(photo);
        ColorSelection(ColorLabels.Next(photo.Color));

        e.Handled = true;
    }

    private void OnKeywordKeyDown(object sender, KeyEventArgs e)
    {
        if (e.Key != Key.Enter || _selection.Count == 0) return;

        ApplyKeywords();
        e.Handled = true;
    }

    /// <summary>Botón de color de la barra: pinta toda la selección.</summary>
    private void OnColorClick(object sender, RoutedEventArgs e)
    {
        if (sender is Button button && button.Tag is string color) ColorSelection(color);
    }

    // ------------------------------------------------------- marcas y deshacer

    /// <summary>Una foto como estaba, para poder deshacer.</summary>
    private sealed record Snapshot(string Path, int Rating, string Color, IReadOnlyList<string> Keywords);

    /// <summary>Hasta este tamaño se escribe en el acto; más grande, en un hilo.</summary>
    private const int SmallBatch = 200;

    private const int UndoLimit = 20;

    /// <summary>Marca de cada ruta según el catálogo, en tandas.</summary>
    private List<Snapshot> ReadMarks(IReadOnlyList<string> paths)
    {
        var stored = new Dictionary<string, CatalogPhoto>(StringComparer.OrdinalIgnoreCase);

        for (int i = 0; i < paths.Count; i += 1000)
        {
            var chunk = new List<string>(1000);
            for (int j = i; j < Math.Min(i + 1000, paths.Count); j++) chunk.Add(paths[j]);

            foreach (var pair in CatalogDb.LoadPhotos(chunk)) stored[pair.Key] = pair.Value;
        }

        return paths.Select(path => stored.TryGetValue(path, out var row)
            ? new Snapshot(path, row.Rating, row.Color, row.Keywords)
            : new Snapshot(path, 0, "", Array.Empty<string>())).ToList();
    }

    private static List<(Snapshot Before, Snapshot After)> Pair(
        List<Snapshot> before, List<Snapshot> after)
        => before.Select((row, i) => (row, after[i])).ToList();

    private static bool Differs(Snapshot before, Snapshot after)
        => before.Rating != after.Rating ||
           before.Color != after.Color ||
           !SameWords(before.Keywords, after.Keywords);

    private static bool SameWords(IReadOnlyList<string> a, IReadOnlyList<string> b)
        => a.Count == b.Count &&
           a.All(name => b.Any(other => string.Equals(name, other, StringComparison.OrdinalIgnoreCase)));

    /// <summary>
    /// Guarda los cambios en el catálogo y en los .xmp, y deja la vuelta atrás.
    /// Pocas fotos se escriben ya; muchas, en un hilo de trabajo.
    /// </summary>
    private void Commit(IReadOnlyList<(Snapshot Before, Snapshot After)> candidates, bool undoable = true)
    {
        var rows = candidates.Where(pair => Differs(pair.Before, pair.After)).ToList();
        if (rows.Count == 0) return;

        ApplyLive(rows);
        if (undoable) PushUndo(rows);

        if (rows.Count <= SmallBatch)
        {
            WriteRows(rows);
            if (HasFilter) ApplyFilter();
            else UpdateStatus();
            return;
        }

        var list = rows.ToList();
        _writes = _writes.ContinueWith(_ => WriteRows(list), TaskScheduler.Default);
        _ = RefreshAfterWriteAsync();
        UpdateStatus();
    }

    private async Task RefreshAfterWriteAsync()
    {
        try
        {
            await _writes;
        }
        catch
        {
            return;
        }

        if (!IsLoaded) return;

        if (HasFilter) ApplyFilter();
        else UpdateStatus();

        // Con muchos cambios, las palabras del filtro se leen después de escribir.
        PopulateFilters();
    }

    /// <summary>Escribe en el catálogo y en los .xmp. No toca la ventana.</summary>
    private void WriteRows(IReadOnlyList<(Snapshot Before, Snapshot After)> rows)
    {
        var marks = rows.Select(row => (row.After.Path, row.After.Rating, row.After.Color)).ToList();
        var words = rows.Where(row => !SameWords(row.Before.Keywords, row.After.Keywords))
                        .Select(row => (row.After.Path, row.After.Keywords)).ToList();

        try
        {
            CatalogDb.SaveMarksMany(marks);
            if (words.Count > 0) CatalogDb.SaveKeywordsMany(words);

            foreach (var (_, after) in rows)
            {
                XmpSidecar.Write(after.Path, new XmpMarks(after.Rating, after.Color, after.Keywords));
            }
        }
        catch (Exception ex)
        {
            // Un disco lleno no debe tumbar la ventana; el catálogo ya tiene la marca.
            Debug.WriteLine(ex);
        }
    }

    /// <summary>Cambia las fichas vivas en el acto, sin esperar al disco.</summary>
    private void ApplyLive(IReadOnlyList<(Snapshot Before, Snapshot After)> rows)
    {
        foreach (var (_, after) in rows)
        {
            if (!_items.TryGetValue(after.Path, out var item)) continue;

            item.Rating = after.Rating;
            item.Color = after.Color;
            item.Keywords = after.Keywords;
        }
    }

    private void PushUndo(IReadOnlyList<(Snapshot Before, Snapshot After)> rows)
    {
        _undo.Add(rows);
        if (_undo.Count > UndoLimit) _undo.RemoveAt(0);
    }

    /// <summary>Vuelve atrás el último cambio de marcas.</summary>
    private void Undo()
    {
        if (_undo.Count == 0) return;

        var change = _undo[^1];
        _undo.RemoveAt(_undo.Count - 1);

        var back = change.Select(row => (Before: row.After, After: row.Before)).ToList();
        Commit(back, undoable: false);
    }

    /// <summary>Estrellas de una foto.</summary>
    private void SetRating(PhotoItem photo, int rating)
    {
        var before = new Snapshot(photo.Path, photo.Rating, photo.Color, photo.Keywords);
        Commit(new[] { (before, before with { Rating = rating }) });
    }

    /// <summary>Aplica un cambio a cada foto seleccionada y lo guarda.</summary>
    private void ChangeSelection(Func<Snapshot, Snapshot> change)
    {
        var paths = SelectionPaths();
        if (paths.Count == 0) return;

        var before = ReadMarks(paths);
        Commit(Pair(before, before.Select(change).ToList()));
    }

    /// <summary>Estrellas para toda la selección.</summary>
    private void RateSelection(int rating) => ChangeSelection(row => row with { Rating = rating });

    /// <summary>Color de etiqueta para toda la selección; vacío lo quita.</summary>
    private void ColorSelection(string color) => ChangeSelection(row => row with { Color = color });

    /// <summary>Guarda la caja de palabras: reemplaza en una foto, suma en varias.</summary>
    private void ApplyKeywords()
    {
        var paths = SelectionPaths();
        if (paths.Count == 0) return;

        var names = KeywordBox.Text
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        bool add = paths.Count > 1;
        var before = ReadMarks(paths);
        var after = before.Select(row => row with
        {
            Keywords = add ? Merge(row.Keywords, names) : names,
        }).ToList();

        Commit(Pair(before, after));
        PopulateFilters();
    }

    /// <summary>Suma palabras clave sin repetir.</summary>
    private static List<string> Merge(IReadOnlyList<string> current, IReadOnlyList<string> added)
    {
        var union = new List<string>(current);

        foreach (string name in added)
        {
            if (!union.Any(other => string.Equals(other, name, StringComparison.OrdinalIgnoreCase)))
            {
                union.Add(name);
            }
        }

        return union;
    }

    // ------------------------------------------------------------- filtros

    private bool HasFilter =>
        _search.Length > 0 || _minRating > 0 || _colorFilter.Length > 0 || _keywordFilter.Length > 0;

    /// <summary>Filtra mientras se escribe, con una pausa corta para no repetir de más.</summary>
    private void OnSearchChanged(object sender, TextChangedEventArgs e)
    {
        if (!_filtersReady) return;

        _searchTimer.Stop();
        _searchTimer.Start();
    }

    /// <summary>Lee los tres combos y deja los filtros en los campos.</summary>
    private void ReadFilters()
    {
        _minRating = RatingFilter.SelectedItem is ComboBoxItem rating &&
                     int.TryParse(rating.Tag?.ToString(), out int value)
            ? value
            : 0;

        _colorFilter = (ColorFilter.SelectedItem as ComboBoxItem)?.Tag?.ToString() ?? "";
        _keywordFilter = (KeywordFilter.SelectedItem as ComboBoxItem)?.Tag?.ToString() ?? "";
    }

    private void OnFilterChanged(object sender, SelectionChangedEventArgs e)
    {
        if (!_filtersReady) return;

        ReadFilters();
        ApplyFilter();
    }

    private void OnClearFiltersClick(object sender, RoutedEventArgs e)
    {
        _searchTimer.Stop();

        _filtersReady = false;
        RatingFilter.SelectedIndex = 0;
        ColorFilter.SelectedIndex = 0;
        KeywordFilter.SelectedIndex = 0;
        SearchBox.Text = "";
        _filtersReady = true;

        _search = "";
        ReadFilters();
        ApplyFilter();
    }

    /// <summary>Vuelve a armar la lista visible con los filtros actuales.</summary>
    private void ApplyFilter()
    {
        // Las fichas de la lista anterior se sueltan, no se esperan al recolector.
        ReleaseRows();
        _rows.Clear();
        _items.Clear();
        _loaded.Clear();

        if (_folder is null)
        {
            _paths = Array.Empty<string>();
        }
        else if (!HasFilter)
        {
            _paths = _allPaths;
        }
        else
        {
            // El filtro se resuelve en SQL; solo vuelven las rutas.
            _paths = CatalogDb.SearchPaths(_folder, _minRating, _colorFilter, _keywordFilter, _search);
        }

        RefreshSelection();

        _columns = -1;
        RebuildRows();
        UpdateStatus();
        UpdateFilmStrip(force: true);
    }

    /// <summary>Después de filtrar, la selección sigue solo con lo que se ve.</summary>
    private void RefreshSelection()
    {
        if (_selection.Count == 0)
        {
            SetLead(null);
            return;
        }

        var visible = new HashSet<string>(_paths, StringComparer.OrdinalIgnoreCase);
        _selection.RemoveWhere(path => !visible.Contains(path));

        if (_selected is not null && _selection.Contains(_selected.Path))
        {
            _selectedIndex = IndexOfPath(_selected.Path);
            return;
        }


        var first = _paths.FirstOrDefault(_selection.Contains);
        if (first is null)
        {
            SetLead(null);
            return;
        }

        SetLead(ItemFor(first));
    }

    private void PopulateFilters()
    {
        _filtersReady = false;

        ColorFilter.Items.Clear();
        ColorFilter.Items.Add(new ComboBoxItem { Content = L.Get("All"), Tag = "" });
        foreach (var label in ColorLabels.All)
        {
            ColorFilter.Items.Add(new ComboBoxItem { Content = L.Get("Color_" + label.Key), Tag = label.Key });
        }

        KeywordFilter.Items.Clear();
        KeywordFilter.Items.Add(new ComboBoxItem { Content = L.Get("All"), Tag = "" });
        if (_catalog is not null && _folder is not null)
        {
            foreach (string name in _catalog.Keywords(_folder))
            {
                KeywordFilter.Items.Add(new ComboBoxItem { Content = name, Tag = name });
            }
        }

        SetCombo(RatingFilter, _minRating.ToString());
        SetCombo(ColorFilter, _colorFilter);
        SetCombo(KeywordFilter, _keywordFilter);

        _filtersReady = true;
    }

    private static void SetCombo(ComboBox combo, string tag)
    {
        for (int i = 0; i < combo.Items.Count; i++)
        {
            if (combo.Items[i] is ComboBoxItem item && (item.Tag?.ToString() ?? "") == tag)
            {
                combo.SelectedIndex = i;
                return;
            }
        }

        if (combo.Items.Count > 0) combo.SelectedIndex = 0;
    }

    /// <summary>Selecciona una sola foto: reemplaza la selección.</summary>
    private void Select(PhotoItem? photo)
    {
        _selection.Clear();
        _anchor = photo?.Path;

        if (photo is not null) _selection.Add(photo.Path);

        SetLead(photo);
        RefreshVisuals();
    }

    /// <summary>Suma o quita una foto, como el clic con Ctrl.</summary>
    private void Toggle(PhotoItem photo)
    {
        if (!_selection.Remove(photo.Path)) _selection.Add(photo.Path);
        _anchor = photo.Path;

        if (_selection.Contains(photo.Path))
        {
            SetLead(photo);
        }
        else if (_selected is not null && !_selection.Contains(_selected.Path))
        {
            SetLead(LeadFromSelection());
        }

        RefreshVisuals();
    }

    /// <summary>Selecciona el tramo entre la última foto y esta, como el clic con Mayúsculas.</summary>
    private void SelectRange(PhotoItem photo)
    {
        int to = IndexOfPath(photo.Path);
        int from = _anchor is null ? -1 : IndexOfPath(_anchor);

        if (to < 0 || from < 0)
        {
            Select(photo);
            return;
        }

        _selection.Clear();
        for (int i = Math.Min(from, to); i <= Math.Max(from, to); i++) _selection.Add(_paths[i]);

        SetLead(photo);
        RefreshVisuals();
    }

    /// <summary>Todas las fotos visibles.</summary>
    private void SelectAll()
    {
        if (_paths.Count == 0) return;

        _selection.Clear();
        foreach (string path in _paths) _selection.Add(path);

        SetLead(LeadFromSelection());
        RefreshVisuals();
    }

    /// <summary>Foto principal: la de la barra de estado y la caja de palabras.</summary>
    private void SetLead(PhotoItem? photo)
    {
        _selected = photo;
        _selectedIndex = photo?.Index ?? -1;

        if (photo is not null) _items[photo.Path] = photo;   // vive aunque su fila salga de pantalla
    }

    /// <summary>Pinta la selección en la cuadrícula, el carrusel y la barra de estado.</summary>
    private void RefreshVisuals()
    {
        SyncSelection();
        UpdateStatus();
        UpdateFilmStrip();
    }

    // ------------------------------------------------------------- carrusel

    /// <summary>Cuántas fotos lleva el carrusel alrededor de la abierta.</summary>
    private const int StripWindow = 60;

    private readonly List<FilmstripItem> _strip = new();
    private int _stripStart = -1;
    private int _stripVersion;

    /// <summary>Para las pruebas: muestra el carrusel, como si se tocara su botón.</summary>
    internal void ShowFilmstripForTest()
    {
        FilmButton.IsChecked = true;
        OnFilmToggle(FilmButton, new RoutedEventArgs());

        // Sin esperar al hilo de fondo: la captura sale en el acto.
        foreach (var item in _strip)
        {
            if (item.Thumb is null && ThumbnailCache.TryLoad(item.Path, out var bitmap) && bitmap is not null)
            {
                item.Thumb = bitmap;
            }
        }

        UpdateLayout();
    }

    private void OnFilmToggle(object sender, RoutedEventArgs e)
    {
        bool show = FilmButton.IsChecked == true;
        FilmStripBar.Visibility = show ? Visibility.Visible : Visibility.Collapsed;

        if (show) UpdateFilmStrip(force: true);
    }

    /// <summary>
    /// Llena el carrusel con las fotos cerca de la abierta y carga sus miniaturas.
    /// Solo vive una ventana de fotos, no toda la carpeta.
    /// </summary>
    private void UpdateFilmStrip(bool force = false)
    {
        if (FilmStripBar.Visibility != Visibility.Visible) return;

        if (_paths.Count == 0)
        {
            _strip.Clear();
            _stripStart = -1;
            FilmStrip.ItemsSource = null;
            return;
        }

        int index = _selectedIndex;
        if (index < 0) index = IndexOfPath(_currentPath ?? "");
        if (index < 0) index = 0;

        int start = Math.Max(0, index - StripWindow / 2);
        int end = Math.Min(_paths.Count, start + StripWindow);
        start = Math.Max(0, end - StripWindow);

        if (force || _stripStart != start || _strip.Count != end - start)
        {
            _stripStart = start;
            _strip.Clear();

            for (int i = start; i < end; i++) _strip.Add(new FilmstripItem(_paths[i]));

            FilmStrip.ItemsSource = null;
            FilmStrip.ItemsSource = _strip;

            LoadStripThumbs(_strip.ToArray(), ++_stripVersion);
        }

        FilmstripItem? current = index >= start && index < _strip.Count ? _strip[index - start] : null;

        foreach (var item in _strip) item.IsCurrent = ReferenceEquals(item, current);
        if (current is not null) FilmStrip.ScrollIntoView(current);
    }

    /// <summary>Miniaturas del carrusel desde la caché, sin frenar la ventana.</summary>
    private void LoadStripThumbs(FilmstripItem[] items, int version)
    {
        Task.Run(() =>
        {
            foreach (var item in items)
            {
                if (version != _stripVersion) return;

                if (!ThumbnailCache.TryLoad(item.Path, out var bitmap) || bitmap is null) continue;

                Dispatcher.InvokeAsync(() =>
                {
                    if (version == _stripVersion) item.Thumb = bitmap;
                });
            }
        });
    }

    private void OnFilmStripMouseDown(object sender, MouseButtonEventArgs e)
    {
        if (FindStripItem(e.OriginalSource as DependencyObject) is not { } item) return;

        e.Handled = true;

        var photo = ItemFor(item.Path);

        if ((Keyboard.Modifiers & ModifierKeys.Control) != 0) Toggle(photo);
        else Select(photo);

        // En la vista de una foto, un clic la abre; en la cuadrícula, dos clics.
        if (!_gridMode || e.ClickCount == 2)
        {
            _ = OpenAsync(item.Path);
            return;
        }

        int row = _selectedIndex / Math.Max(1, _columns);
        if (row >= 0 && row < _rows.Count) GridList.ScrollIntoView(_rows[row]);
        GridList.Focus();
    }

    private static FilmstripItem? FindStripItem(DependencyObject? source)
    {
        while (source is not null)
        {
            if (source is FrameworkElement { DataContext: FilmstripItem item }) return item;
            source = VisualTreeHelper.GetParent(source);
        }

        return null;
    }

    /// <summary>Primera foto seleccionada que todavía está en la lista.</summary>
    private PhotoItem? LeadFromSelection()
    {
        foreach (string path in _paths)
        {
            if (_selection.Contains(path)) return ItemFor(path);
        }

        return null;
    }

    /// <summary>Pinta la selección en las fichas vivas.</summary>
    private void SyncSelection()
    {
        foreach (var item in _items.Values.ToList())
        {
            item.IsSelected = _selection.Contains(item.Path);
        }
    }

    private int IndexOfPath(string path)
    {
        for (int i = 0; i < _paths.Count; i++)
        {
            if (string.Equals(_paths[i], path, StringComparison.OrdinalIgnoreCase)) return i;
        }

        return -1;
    }

    /// <summary>Rutas seleccionadas, en el orden de la lista visible.</summary>
    private List<string> SelectionPaths() => _paths.Where(_selection.Contains).ToList();

    /// <summary>Selecciona la foto en una posición de la lista visible.</summary>
    private void SelectAt(int index)
    {
        if (index < 0 || index >= _paths.Count) return;

        Select(ItemFor(_paths[index]));
        _selectedIndex = index;

        int row = index / Math.Max(1, _columns);
        if (row >= 0 && row < _rows.Count) GridList.ScrollIntoView(_rows[row]);
    }

    private PhotoItem ItemAt(int index) => ItemFor(_paths[index]);

    private void MoveSelection(int delta)
    {
        if (_paths.Count == 0) return;

        int index = _selectedIndex < 0 ? 0 : _selectedIndex;
        SelectAt(Math.Clamp(index + delta, 0, _paths.Count - 1));
    }

    // ------------------------------------------------------------- una foto

    private async void OnOpenClick(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFileDialog
        {
            Title = "Abrir RAW",
            Filter = BuildFilter(),
        };

        if (dialog.ShowDialog(this) == true)
        {
            await OpenAsync(dialog.FileName);
        }
    }

    private static string BuildFilter()
    {
        string patterns = string.Join(";", RawLoader.Extensions.Select(e => "*" + e));
        return $"Archivos RAW ({patterns})|{patterns}|Todos los archivos (*.*)|*.*";
    }

    public async Task OpenAsync(string path)
    {
        if (_busy) return;

        SaveDevelop();

        if (!File.Exists(path))
        {
            MessageBox.Show(this, L.Format("Msg_NoFile", path), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Warning);
            return;
        }

        _busy = true;
        _currentPath = path;
        FileNameText.Text = Path.GetFileName(path);
        CameraText.Text = L.Get("Opening");
        ExifText.Text = "";
        SizeText.Text = "";
        ColorText.Text = "";
        Mouse.OverrideCursor = Cursors.Wait;

        try
        {
            bool colorManaged = ColorToggle.IsChecked == true;
            var result = await Task.Run(() => RawLoader.Load(path, colorManaged));
            ApplyResult(result);
            SetMode(grid: false);
            LoadDevelop(path);
        }
        catch (Exception ex)
        {
            _current = null;
            Viewer.SetImage(null);
            CameraText.Text = "";
            MessageBox.Show(this, L.Format("Msg_OpenFile", ex.Message),
                "LightSeeAI", MessageBoxButton.OK, MessageBoxImage.Error);
        }
        finally
        {
            Mouse.OverrideCursor = null;
            _busy = false;
            UpdateZoomLabel();
        }
    }

    private void ApplyResult(LoadResult result)
    {
        _current = result;
        Viewer.SetImage(result.Image);
        ShowInfo(result);
    }

    /// <summary>Carga síncrona para las pruebas sin pantalla (modo --render).</summary>
    public void LoadForTest(string path)
    {
        _currentPath = path;
        FileNameText.Text = Path.GetFileName(path);
        ApplyResult(RawLoader.Load(path, ColorToggle.IsChecked == true));
        SetMode(grid: false);

        // El panel muestra los ajustes guardados, sin reemplazar la imagen por la vista previa.
        _develop = XmpSidecar.ReadDevelop(path) ?? DevelopSettings.Default;
        ShowDevelop(_develop);
        UpdateLayout();
        Viewer.FitToView();
    }

    /// <summary>Indexa una carpeta sin despachador, para dibujar la ventana fuera de pantalla.</summary>
    public void LoadFolderForTest(string folder, bool loadThumbs = true)
    {
        _live = false;
        if (_catalog is null && _catalogPath is null) UseCatalogForTest(":memory:");
        _folder = folder;

        ReleaseRows();
        _rows.Clear();
        _items.Clear();
        _loaded.Clear();
        _allPaths.Clear();
        _paths = Array.Empty<string>();
        _selection.Clear();
        _anchor = null;
        _undo.Clear();
        _version++;

        var found = ReadFolder(folder, prune: false);
        _allPaths.AddRange(found.Paths);
        _disk = found.Disk;
        _missing = found.Missing;

        var watch = Stopwatch.StartNew();
        Task.Run(async () =>
        {
            await FolderIndexer.RunAsync(_allPaths.ToList(),
                (path, result, error) => ApplyThumb(path, result, error, _version),
                CancellationToken.None);
        }).GetAwaiter().GetResult();
        watch.Stop();

        CatalogDb.Flush();
        _indexSeconds = watch.Elapsed.TotalSeconds;

        // Sin virtualización para que el dibujo fuera de pantalla genere todas las filas.
        if (loadThumbs) VirtualizingPanel.SetIsVirtualizing(GridList, false);

        _columns = -1;
        SetMode(grid: true);
        ApplyFilter();

        if (loadThumbs)
        {
            foreach (var row in _rows)
            {
                if (!row.Loaded) row.Attach(LoadRow(row));
            }
        }

        if (_paths.Count > 0) SelectAt(0);

        UpdateLayout();
        GridList.UpdateLayout();

        if (!loadThumbs) UpdateVisibleThumbs();
    }

    // --------------------------------------------------------------- pruebas

    internal int LoadedThumbCount => _loaded.Count;

    /// <summary>Fichas vivas ahora mismo, para la prueba de escala.</summary>
    internal int LiveItemCount => _items.Count;

    internal int PhotoCount => _paths.Count;

    /// <summary>Rutas visibles ahora mismo, para las pruebas.</summary>
    internal IReadOnlyList<string> VisiblePaths => _paths;

    /// <summary>Ajustes de revelado de la foto abierta, para las pruebas.</summary>
    internal DevelopSettings DevelopForTest => _develop;

    internal bool DevelopPanelForTest => DevelopPanel.Visibility == Visibility.Visible;

    internal DevelopSettings? DevelopClipboardForTest => _developClipboard;

    internal void CopyDevelopForTest() => CopyDevelop();

    internal void PasteDevelopForTest() => PasteDevelop();

    internal Task<int> ApplyDevelopToSelectionForTestAsync(IReadOnlyList<string> paths)
        => ApplyDevelopToSelectionAsync(paths);

    internal int MissingCountForTest => _missing.Count;

    internal bool MissingBarForTest => MissingBar.Visibility == Visibility.Visible;

    internal int RowCount => _rows.Count;

    internal int ColumnCount => _columns;

    /// <summary>Marca estrellas como un clic, para las pruebas.</summary>
    internal void RateForTest(int index, int rating) => SetRating(ItemAt(index), rating);

    internal int RatingForTest(int index) => ItemAt(index).Rating;

    /// <summary>Pasa al color siguiente, como un clic en la franja.</summary>
    internal void CycleColorForTest(int index) => ColorSelection(ColorLabels.Next(ItemAt(index).Color));

    internal int SelectionCountForTest => _selection.Count;

    internal void SelectOnlyForTest(int index) => Select(ItemAt(index));

    internal void ToggleForTest(int index) => Toggle(ItemAt(index));

    internal void SelectRangeForTest(int from, int to)
    {
        SelectOnlyForTest(from);
        SelectRange(ItemAt(to));
    }

    internal void SelectAllForTest() => SelectAll();

    internal void RateSelectionForTest(int rating) => RateSelection(rating);

    internal void ColorSelectionForTest(string color) => ColorSelection(color);

    /// <summary>Escribe en la caja de palabras y pulsa Enter, como el usuario.</summary>
    internal void KeywordsForTest(string text)
    {
        KeywordBox.Text = text;
        ApplyKeywords();
    }

    internal IReadOnlyList<string> KeywordsForTest(int index) => ItemAt(index).Keywords;

    internal int UndoCountForTest => _undo.Count;

    internal void UndoForTest() => Undo();

    internal string ColorForTest(int index) => ItemAt(index).Color;

    /// <summary>Busca como si se escribiera en el campo, para las pruebas.</summary>
    internal void SearchForTest(string text)
    {
        _filtersReady = false;
        SearchBox.Text = text;
        _filtersReady = true;

        _search = text.Trim();
        ApplyFilter();
    }

    /// <summary>Aplica filtros como los combos de la barra.</summary>
    internal void FilterForTest(int minRating, string color, string keyword)
    {
        _minRating = minRating;
        _colorFilter = color;
        _keywordFilter = keyword;
        ApplyFilter();
    }

    /// <summary>Desplaza la cuadrícula a una fila y deja correr el dibujo.</summary>
    internal void ScrollToRow(int row)
    {
        if (row < 0 || row >= _rows.Count) return;

        GridList.ScrollIntoView(_rows[row]);
        UpdateLayout();
        GridList.UpdateLayout();
        UpdateVisibleThumbs();
        Dispatcher.Invoke(() => { }, DispatcherPriority.ApplicationIdle);
    }

    /// <summary>Solo para la medición: carga todas las miniaturas a la vez.</summary>
    internal void LoadAllThumbs()
    {
        for (int i = 0; i < _paths.Count; i++)
        {
            var item = ItemAt(i);
            if (item.LoadThumb()) _loaded.Add(item);
        }
    }

    internal void ReleaseAllThumbs()
    {
        var live = new HashSet<PhotoItem>();
        foreach (var row in _rows)
        {
            if (!row.Loaded) continue;
            foreach (var item in row.Items) live.Add(item);
        }

        if (_selected is not null) live.Add(_selected);

        foreach (var item in _items.Values.ToList())
        {
            item.ReleaseThumb();
            if (!live.Contains(item)) _items.Remove(item.Path);
        }

        _loaded.Clear();
    }

    private void ShowInfo(LoadResult result)
    {
        var i = result.Info;
        CameraText.Text = i.Camera;
        ExifText.Text = string.Join("   ", new[]
        {
            i.Lens != "—" ? i.Lens : null,
            i.Exposure != "—" ? i.Exposure : null,
            i.Aperture != "—" ? i.Aperture : null,
            i.Iso != "—" ? "ISO " + i.Iso : null,
            i.FocalLength != "—" ? i.FocalLength : null,
            i.DateTaken != "—" ? i.DateTaken : null,
        }.Where(s => !string.IsNullOrWhiteSpace(s)));

        SizeText.Text = $"{i.Width}×{i.Height}   {i.FileBytes / 1024.0 / 1024.0:F1} MB";
        ColorText.Text = $"{result.ColorNote}   ·   RAW {result.DecodeMs:F0} ms   ·   color {result.ColorMs:F0} ms   ·   total {result.TotalMs:F0} ms";
    }

    private async void OnColorToggleClick(object sender, RoutedEventArgs e)
    {
        if (_currentPath is not null && !_gridMode)
        {
            await OpenAsync(_currentPath);
        }
    }

    // ------------------------------------------------------------- modo y estado

    private void SetMode(bool grid)
    {
        _gridMode = grid;
        GridModeButton.IsChecked = grid;
        PhotoModeButton.IsChecked = !grid;

        GridList.Visibility = grid ? Visibility.Visible : Visibility.Collapsed;
        Viewer.Visibility = grid ? Visibility.Collapsed : Visibility.Visible;
        ZoomGroup.Visibility = grid ? Visibility.Collapsed : Visibility.Visible;

        DevelopPanel.Visibility = grid ? Visibility.Collapsed : Visibility.Visible;
        DevelopPanel.IsEnabled = _currentPath is not null;

        UpdateGridHint();
        UpdateZoomLabel();
        UpdateStatus();
        UpdateFilmStrip();

        if (grid) ScheduleVisibleUpdate();
    }

    private void OnGridModeClick(object sender, RoutedEventArgs e) => SetMode(grid: true);

    private void OnPhotoModeClick(object sender, RoutedEventArgs e)
    {
        if (_current is null && _selected is not null)
        {
            _ = OpenAsync(_selected.Path);
            return;
        }

        SetMode(grid: false);
    }

    private void UpdateStatus()
    {
        if (!_gridMode) return;

        FileNameText.Text = _folder is null ? L.Get("NoFolder") : _folder;
        CameraText.Text = _paths.Count == 0
            ? ""
            : HasFilter
                ? L.Format("PhotoCountFiltered", _paths.Count, _allPaths.Count)
                : L.Format("PhotoCount", _paths.Count);

        if (_selection.Count > 1) CameraText.Text += "   ·   " + L.Format("SelectedCount", _selection.Count);

        if (_selected is not null)
        {
            // En la cuadrícula basta con la cámara; el resto se ve en la ficha y en la foto.
            ExifText.Text = _selected.Metadata.Camera;
            SizeText.Text = "";
        }
        else
        {
            ExifText.Text = "";
            SizeText.Text = "";
        }

        KeywordBox.IsEnabled = _selection.Count > 0;
        if (!KeywordBox.IsKeyboardFocusWithin)
        {
            KeywordBox.Text = _selected?.KeywordsText ?? "";
        }

        var parts = new List<string>(3);
        if (_indexSeconds > 0) parts.Add(L.Format("Indexed", _indexSeconds.ToString("F1")));
        if (_cacheHits > 0) parts.Add(L.Format("CacheCount", _cacheHits));
        if (_failed > 0) parts.Add(L.Format("FailedCount", _failed));
        parts.Add(DisplayProfile.Name);

        ColorText.Text = string.Join("   ·   ", parts);
    }

    private void UpdateZoomLabel()
    {
        bool hasPhoto = Viewer.Source is not null;
        ZoomLabel.Text = hasPhoto ? $"{Viewer.ZoomPercent:F0} %" : "";
        ZoomLabel.Visibility = hasPhoto ? Visibility.Visible : Visibility.Collapsed;
    }

    // ------------------------------------------------------------- revelado

    /// <summary>Lee los ajustes del .xmp y arma la vista previa.</summary>
    private void LoadDevelop(string path)
    {
        _develop = XmpSidecar.ReadDevelop(path) ?? DevelopSettings.Default;
        _developDirty = false;
        _developBase = _current is null ? null : Develop.Downscale(_current.Image, Develop.PreviewSide);

        ShowDevelop(_develop);
        RenderDevelop();
    }

    /// <summary>Pone los controles en los valores dados, sin disparar guardados.</summary>
    private void ShowDevelop(DevelopSettings settings)
    {
        _developReady = false;

        ExposureSlider.Value = settings.Exposure;
        TemperatureSlider.Value = settings.Temperature;
        TintSlider.Value = settings.Tint;
        SaturationSlider.Value = settings.Saturation;
        CurveBox.SetPoints(settings.EffectiveCurve);

        _developReady = true;
        UpdateDevelopLabels();
    }

    /// <summary>Dibuja la vista previa con los ajustes de ahora.</summary>
    private void RenderDevelop()
    {
        if (_developBase is null) return;

        var watch = Stopwatch.StartNew();
        var image = Develop.Apply(_developBase, _develop);
        watch.Stop();

        Viewer.ReplaceImage(image);
        DevelopNote.Text = L.Format("NotePreview", image.PixelWidth, image.PixelHeight,
            watch.Elapsed.TotalMilliseconds.ToString("F0"));
    }

    private void UpdateDevelopLabels()
    {
        ExposureValue.Text = _develop.Exposure.ToString("0.00") + " EV";
        TemperatureValue.Text = Math.Round(_develop.Temperature).ToString("0") + " K";
        TintValue.Text = Math.Round(_develop.Tint).ToString("+0;-0;0");
        SaturationValue.Text = Math.Round(_develop.Saturation).ToString("+0;-0;0");
    }

    private void OnDevelopChanged(object sender, RoutedPropertyChangedEventArgs<double> e)
    {
        if (!_developReady) return;

        _develop = _develop with
        {
            Exposure = ExposureSlider.Value,
            Temperature = TemperatureSlider.Value,
            Tint = TintSlider.Value,
            Saturation = SaturationSlider.Value,
        };

        DevelopChanged();
    }

    private void OnCurveChanged(object? sender, EventArgs e)
    {
        if (!_developReady) return;

        _develop = _develop with { Curve = CurveBox.Points.ToList() };
        DevelopChanged();
    }

    private void DevelopChanged()
    {
        UpdateDevelopLabels();
        _developDirty = true;

        _developTimer.Stop();
        _developTimer.Start();

        _developSaveTimer.Stop();
        _developSaveTimer.Start();
    }

    private void OnResetDevelopClick(object sender, RoutedEventArgs e)
    {
        _develop = DevelopSettings.Default;
        ShowDevelop(_develop);
        _developDirty = true;
        RenderDevelop();
        SaveDevelop();
    }

    /// <summary>Guarda los ajustes en el .xmp, junto con las marcas del catálogo.</summary>
    private void SaveDevelop()
    {
        if (!_developDirty || _currentPath is null) return;

        var stored = CatalogDb.LoadPhotos(new[] { _currentPath });
        XmpMarks? marks = stored.TryGetValue(_currentPath, out var row)
            ? new XmpMarks(row.Rating, row.Color, row.Keywords)
            : null;

        XmpSidecar.Write(_currentPath, marks, _develop);
        _developDirty = false;
    }

    // ------------------------------------------------ ajustes entre fotos

    /// <summary>Guarda una copia de los ajustes de esta foto.</summary>
    private void CopyDevelop()
    {
        if (_currentPath is null) return;

        SaveDevelop();
        _developClipboard = _develop;
        PasteDevelopButton.IsEnabled = true;
        DevelopNote.Text = L.Get("NoteCopied");
    }

    /// <summary>Pone en esta foto los ajustes copiados.</summary>
    private void PasteDevelop()
    {
        if (_currentPath is null || _developClipboard is null) return;

        _develop = _developClipboard;
        ShowDevelop(_develop);
        RenderDevelop();
        _developDirty = true;
        SaveDevelop();

        DevelopNote.Text = L.Get("NotePasted");
    }

    /// <summary>Escribe los ajustes de esta foto en cada ruta, sin tocar sus marcas.</summary>
    private async Task<int> ApplyDevelopToSelectionAsync(IReadOnlyList<string> paths)
    {
        SaveDevelop();
        var settings = _develop;

        return await Task.Run(() => paths.Count(path => !XmpSidecar.Write(path, develop: settings)));
    }

    private void OnCopyDevelopClick(object sender, RoutedEventArgs e) => CopyDevelop();

    private void OnPasteDevelopClick(object sender, RoutedEventArgs e) => PasteDevelop();

    private async void OnApplyDevelopClick(object sender, RoutedEventArgs e)
    {
        if (_currentPath is null) return;

        var paths = SelectionPaths();
        if (paths.Count < 2)
        {
            DevelopNote.Text = L.Get("NoteApplyNeedTwo");
            return;
        }

        var answer = MessageBox.Show(this,
            L.Format("Msg_ConfirmApply", paths.Count),
            L.Get("Msg_ApplyTitle"), MessageBoxButton.YesNo, MessageBoxImage.Question);

        if (answer != MessageBoxResult.Yes) return;

        Mouse.OverrideCursor = Cursors.Wait;
        try
        {
            int failed = await ApplyDevelopToSelectionAsync(paths);

            DevelopNote.Text = failed == 0
                ? L.Format("NoteApplied", paths.Count)
                : L.Format("NoteAppliedSome", paths.Count - failed, paths.Count, failed);
        }
        finally
        {
            Mouse.OverrideCursor = null;
        }
    }

    private async void OnExportClick(object sender, RoutedEventArgs e)
    {
        if (_currentPath is null) return;

        SaveDevelop();

        var dialog = new SaveFileDialog
        {
            Title = L.Get("ExportTitle"),
            Filter = "JPEG (*.jpg)|*.jpg",
            DefaultExt = ".jpg",
            AddExtension = true,
            OverwritePrompt = false,   // la opción de no pisar la da la app
            FileName = Path.GetFileNameWithoutExtension(_currentPath) + ".jpg",
            InitialDirectory = Path.GetDirectoryName(_currentPath),
        };

        if (dialog.ShowDialog(this) != true) return;

        if (dialog.FileName.Trim().Length == 0) return;

        string source = _currentPath;
        string target = dialog.FileName;

        // Guardar en otro formato nunca pisa en silencio: elige entre conservar
        // las dos fotos o reemplazar la que ya está.
        if (File.Exists(target))
        {
            string folder = Path.GetDirectoryName(target) ?? Path.GetDirectoryName(source)!;
            string free = JpegExporter.FreeName(folder, Path.GetFileNameWithoutExtension(target));

            var choice = ExportExistsDialog.Ask(this, Path.GetFileName(target), Path.GetFileName(free));

            if (choice == ExportExistsChoice.Cancel) return;
            if (choice == ExportExistsChoice.KeepBoth) target = free;
        }
        var settings = _develop;
        var watch = Stopwatch.StartNew();

        Mouse.OverrideCursor = Cursors.Wait;
                    DevelopNote.Text = L.Get("ExportingNote");

        try
        {
            await Task.Run(() => JpegExporter.Export(source, settings, target));
            watch.Stop();
            DevelopNote.Text = L.Format("NoteExported", Path.GetFileName(target),
                watch.Elapsed.TotalSeconds.ToString("F1"));
        }
        catch (Exception ex)
        {
            DevelopNote.Text = L.Get("NoteExportFailed");
            MessageBox.Show(this, L.Format("Msg_ExportOne", ex.Message), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
        finally
        {
            Mouse.OverrideCursor = null;
        }
    }

    // ------------------------------------------------------- lote y ayuda

    /// <summary>Exporta la selección a una carpeta, con los ajustes de cada foto.</summary>
    private async void OnExportSelectionClick(object sender, RoutedEventArgs e)
    {
        var paths = SelectionPaths();

        if (paths.Count == 0)
        {
            MessageBox.Show(this, L.Get("Msg_PickPhotos"), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        SaveDevelop();   // la foto a la vista puede tener ajustes sin guardar

        var dialog = new OpenFolderDialog { Title = L.Get("ExportSelTitle") };
        if (dialog.ShowDialog(this) != true) return;

        string folder = dialog.FolderName;

        int done = 0;
        int failed = 0;
        string? firstError = null;

        Mouse.OverrideCursor = Cursors.Wait;
        CancelButton.Visibility = Visibility.Collapsed;
        ProgressArea.Visibility = Visibility.Visible;
        IndexBar.Maximum = paths.Count;
        IndexBar.Value = 0;
        ProgressText.Text = L.Format("Exporting", 0, paths.Count);

        var watch = Stopwatch.StartNew();

        try
        {
            await Task.Run(() =>
            {
                // Leer los .xmp fuera de la interfaz: con muchas fotos se nota.
                var settings = paths.ToDictionary(
                    path => path,
                    path => XmpSidecar.ReadDevelop(path) ?? DevelopSettings.Default,
                    StringComparer.OrdinalIgnoreCase);

                foreach (string path in paths)
                {
                    string target = JpegExporter.FreeName(folder, Path.GetFileNameWithoutExtension(path));

                    try
                    {
                        JpegExporter.Export(path, settings[path], target);
                    }
                    catch (Exception ex)
                    {
                        failed++;
                        firstError ??= ex.Message;
                    }

                    int now = ++done;
                    Dispatcher.InvokeAsync(() =>
                    {
                        IndexBar.Value = now;
                        ProgressText.Text = L.Format("Exporting", now, paths.Count);
                    });
                }
            });
        }
        finally
        {
            watch.Stop();
            Mouse.OverrideCursor = null;
            ProgressArea.Visibility = Visibility.Collapsed;
            CancelButton.Visibility = Visibility.Visible;
        }

        string message = L.Format("ExportSummary", done - failed, paths.Count,
            watch.Elapsed.TotalSeconds.ToString("F1"));
        if (failed > 0) message += "\n\n" + L.Format("ExportFailedCount", failed, firstError);

        MessageBox.Show(this, message, "LightSeeAI", MessageBoxButton.OK,
            failed == 0 ? MessageBoxImage.Information : MessageBoxImage.Warning);
    }

    /// <summary>Renombra la selección con un nombre base y un número.</summary>
    private async void OnRenameClick(object sender, RoutedEventArgs e)
    {
        var paths = SelectionPaths();

        if (paths.Count == 0)
        {
            MessageBox.Show(this, L.Get("Msg_PickPhotos"), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        var dialog = new RenameDialog(paths.Count, Path.GetFileName(paths[0])) { Owner = this };
        if (dialog.ShowDialog() != true) return;

        var plan = BuildRenamePlan(paths, dialog.Prefix, dialog.Start, out string? conflict);
        if (plan is null)
        {
            MessageBox.Show(this, L.Format("Msg_RenameConflict", conflict), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Warning);
            return;
        }

        var moves = plan
            .Where(row => !string.Equals(row.Old, row.New, StringComparison.OrdinalIgnoreCase))
            .ToList();

        var moved = new List<(string Old, string New)>(moves.Count);
        string? error = null;

        try
        {
            foreach (var (oldPath, newPath) in moves)
            {
                File.Move(oldPath, newPath);
                moved.Add((oldPath, newPath));

                string oldSidecar = XmpSidecar.PathFor(oldPath);
                if (File.Exists(oldSidecar))
                {
                    File.Move(oldSidecar, XmpSidecar.PathFor(newPath), overwrite: true);
                }
            }
        }
        catch (Exception ex)
        {
            // Una foto con el archivo tomado no debe dejar el catálogo sin arreglar.
            error = ex.Message;
        }

        CatalogDb.MovePaths(moved);

        if (_folder is not null) await OpenFolderAsync(_folder);

        _selection.Clear();
        foreach (var (oldPath, newPath) in plan)
        {
            _selection.Add(File.Exists(newPath) ? newPath : oldPath);
        }

        _anchor = _selection.Contains(plan[0].New) ? plan[0].New : plan[0].Old;

        RefreshSelection();
        RefreshVisuals();

        if (error is not null)
        {
            MessageBox.Show(this, L.Format("Msg_RenamePartial", moved.Count, moves.Count, error),
                "LightSeeAI", MessageBoxButton.OK, MessageBoxImage.Warning);
        }
    }

    /// <summary>Arma los nombres nuevos. Null si alguno pisa otro archivo.</summary>
    private static List<(string Old, string New)>? BuildRenamePlan(
        IReadOnlyList<string> paths, string prefix, int start, out string? conflict)
    {
        conflict = null;
        prefix = prefix.Trim();
        if (prefix.Length == 0) return null;

        string folder = Path.GetDirectoryName(paths[0])!;
        string digits = RenameDialog.Digits(start, paths.Count);
        var plan = new List<(string Old, string New)>(paths.Count);

        for (int i = 0; i < paths.Count; i++)
        {
            string extension = Path.GetExtension(paths[i]);
            string target = Path.Combine(folder, prefix + "_" + (start + i).ToString(digits) + extension);

            if (File.Exists(target) &&
                !string.Equals(target, paths[i], StringComparison.OrdinalIgnoreCase))
            {
                conflict = Path.GetFileName(target);
                return null;
            }

            plan.Add((paths[i], target));
        }

        return plan;
    }

    /// <summary>Pide etiquetas a la IA local para la foto principal.</summary>
    private async void OnSuggestClick(object sender, RoutedEventArgs e)
    {
        string? path = _selected?.Path ?? _currentPath;   // la foto principal manda

        if (path is null || !File.Exists(path))
        {
            MessageBox.Show(this, L.Get("Msg_PickPhoto"), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        AiPanel.Visibility = Visibility.Visible;
        AiList.ItemsSource = null;
        AiAddButton.IsEnabled = false;
        AiNote.Text = L.Get("NotePreparingModel");

        try
        {
            // Solo se usa si el paquete no trae el modelo.
            var progress = new Progress<double>(value =>
                AiNote.Text = L.Format("NoteDownloading", value.ToString("P0")));

            if (!await Tagger.EnsureModelAsync(progress))
            {
                AiNote.Text = L.Get("NoteModelFailed") + Detail();
                return;
            }

            AiNote.Text = L.Format("NoteAnalyzing", Path.GetFileName(path));
            var tags = await Tagger.SuggestAsync(path, 6);

            if (tags.Count == 0)
            {
                AiNote.Text = L.Get("NoteNoTags") + Detail();
                return;
            }

            _suggestions = tags.Select(tag => tag.Name).ToList();
            AiList.ItemsSource = tags.Select(tag => $"{tag.Name} — {tag.Score:P0}").ToList();
            AiAddButton.IsEnabled = true;
            AiNote.Text = L.Get("NoteTagsHint");
        }
        catch (Exception ex)
        {
            AiNote.Text = L.Format("NoteAnalyzeFailed", ex.Message);
        }

        // Motivo del fallo, si lo hay, como una frase corta.
        string Detail() => Tagger.LastError is null ? "" : " " + Tagger.LastError;
    }

    private void OnAiAddClick(object sender, RoutedEventArgs e)
    {
        if (_suggestions.Count == 0) return;

        var current = (_selected?.Keywords ?? Array.Empty<string>()).ToList();
        KeywordBox.Text = string.Join(", ", Merge(current, _suggestions));
        ApplyKeywords();

        AiPanel.Visibility = Visibility.Collapsed;
    }

    private void OnAiCloseClick(object sender, RoutedEventArgs e)
        => AiPanel.Visibility = Visibility.Collapsed;

    /// <summary>Abre la carpeta del registro de errores.</summary>
    private void OnHelpClick(object sender, RoutedEventArgs e)
    {
        try
        {
            Directory.CreateDirectory(App.DataFolder);
            Process.Start(new ProcessStartInfo(App.DataFolder) { UseShellExecute = true });
        }
        catch (Exception ex)
        {
            Debug.WriteLine(ex);
        }

        MessageBox.Show(this,
            L.Format("Msg_Help", App.CrashLogPath),
            L.Get("Help"), MessageBoxButton.OK, MessageBoxImage.Information);
    }

    // ------------------------------------------------------------- catálogo

    /// <summary>Revisión rápida y copia diaria, una vez al abrir la app.</summary>
    private void StartCatalogMaintenance()
    {
        // Con un catálogo de prueba no se toca la carpeta real de copias.
        if (_catalogPath is not null) return;

        _ = Task.Run(() =>
        {
            try
            {
                var catalog = CatalogDb;
                var check = catalog.CheckIntegrity(full: false);

                if (!check.Ok)
                {
                    Dispatcher.InvokeAsync(() => MessageBox.Show(this,
                        L.Format("Msg_CatalogProblem", check.Detail, PhotoCatalog.BackupFolder),
                        "LightSeeAI", MessageBoxButton.OK, MessageBoxImage.Warning));
                    return;
                }

                catalog.BackupIfDue(TimeSpan.FromDays(1));
            }
            catch (Exception ex)
            {
                Debug.WriteLine(ex);
            }
        });
    }

    private async void OnBackupClick(object sender, RoutedEventArgs e)
    {
        Mouse.OverrideCursor = Cursors.Wait;

        try
        {
            string path = await Task.Run(CatalogDb.Backup);
            MessageBox.Show(this, L.Format("Msg_BackupDone", path), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Information);
        }
        catch (Exception ex)
        {
            MessageBox.Show(this, L.Format("Msg_BackupFailed", ex.Message), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
        finally
        {
            Mouse.OverrideCursor = null;
        }
    }

    private async void OnCheckClick(object sender, RoutedEventArgs e)
    {
        Mouse.OverrideCursor = Cursors.Wait;

        try
        {
            var (ok, detail) = await Task.Run(() => CatalogDb.CheckIntegrity(full: true));

            MessageBox.Show(this,
                ok
                    ? L.Get("Msg_CatalogHealthy")
                    : L.Format("Msg_CatalogRestore", detail, PhotoCatalog.BackupFolder),
                "LightSeeAI", MessageBoxButton.OK,
                ok ? MessageBoxImage.Information : MessageBoxImage.Warning);
        }
        catch (Exception ex)
        {
            MessageBox.Show(this, L.Format("Msg_CatalogFailed", ex.Message), "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
        finally
        {
            Mouse.OverrideCursor = null;
        }
    }

    // ------------------------------------------------------------- controles

    private void OnFitClick(object sender, RoutedEventArgs e) => Viewer.FitToView();

    private void OnActualSizeClick(object sender, RoutedEventArgs e) => Viewer.ActualSize();

    private void OnZoomInClick(object sender, RoutedEventArgs e) => Viewer.ZoomBy(1.25);

    private void OnZoomOutClick(object sender, RoutedEventArgs e) => Viewer.ZoomBy(1 / 1.25);

    private void OnPreviewKeyDown(object sender, KeyEventArgs e)
    {
        // Mientras se escribe, las teclas son del cuadro de texto.
        if (Keyboard.FocusedElement is TextBox) return;

        if (Keyboard.Modifiers == ModifierKeys.Control)
        {
            if (e.Key == Key.A)
            {
                SelectAll();
                e.Handled = true;
                return;
            }

            if (e.Key == Key.Z)
            {
                Undo();
                e.Handled = true;
                return;
            }
        }

        if (_gridMode)
        {
            switch (e.Key)
            {
                case Key.Escape:
                    if (_selection.Count > 1) Select(LeadFromSelection());
                    e.Handled = true;
                    return;
                case Key.Left:
                    MoveSelection(-1);
                    e.Handled = true;
                    return;
                case Key.Right:
                    MoveSelection(1);
                    e.Handled = true;
                    return;
                case Key.Up:
                    MoveSelection(-Math.Max(1, _columns));
                    e.Handled = true;
                    return;
                case Key.Down:
                    MoveSelection(Math.Max(1, _columns));
                    e.Handled = true;
                    return;
                case Key.Home:
                    SelectAt(0);
                    e.Handled = true;
                    return;
                case Key.End:
                    SelectAt(_paths.Count - 1);
                    e.Handled = true;
                    return;
                case Key.D0:
                case Key.NumPad0:
                    RateSelection(0);
                    e.Handled = true;
                    return;
                case Key.D1:
                case Key.NumPad1:
                    RateSelection(1);
                    e.Handled = true;
                    return;
                case Key.D2:
                case Key.NumPad2:
                    RateSelection(2);
                    e.Handled = true;
                    return;
                case Key.D3:
                case Key.NumPad3:
                    RateSelection(3);
                    e.Handled = true;
                    return;
                case Key.D4:
                case Key.NumPad4:
                    RateSelection(4);
                    e.Handled = true;
                    return;
                case Key.D5:
                case Key.NumPad5:
                    RateSelection(5);
                    e.Handled = true;
                    return;
                case Key.Enter:
                    if (_selected is not null) _ = OpenAsync(_selected.Path);
                    e.Handled = true;
                    return;
            }

            return;
        }

        switch (e.Key)
        {
            case Key.Escape:
                SetMode(grid: true);
                e.Handled = true;
                break;
            case Key.F:
                Viewer.FitToView();
                e.Handled = true;
                break;
            case Key.D1:
            case Key.NumPad1:
                Viewer.ActualSize();
                e.Handled = true;
                break;
            case Key.Add:
            case Key.OemPlus:
                Viewer.ZoomBy(1.25);
                e.Handled = true;
                break;
            case Key.Subtract:
            case Key.OemMinus:
                Viewer.ZoomBy(1 / 1.25);
                e.Handled = true;
                break;
            case Key.O when Keyboard.Modifiers == ModifierKeys.Control:
                OnOpenClick(this, new RoutedEventArgs());
                e.Handled = true;
                break;
        }
    }

    private void OnDragOver(object sender, DragEventArgs e)
    {
        e.Effects = e.Data.GetDataPresent(DataFormats.FileDrop) ? DragDropEffects.Copy : DragDropEffects.None;
        e.Handled = true;
    }

    private async void OnDrop(object sender, DragEventArgs e)
    {
        if (e.Data.GetData(DataFormats.FileDrop) is not string[] dropped || dropped.Length == 0)
        {
            return;
        }

        string first = dropped[0];

        if (Directory.Exists(first))
        {
            await OpenFolderAsync(first);
            return;
        }

        string ext = Path.GetExtension(first).ToLowerInvariant();
        if (!RawLoader.Extensions.Contains(ext))
        {
            MessageBox.Show(this, "El archivo no tiene una extensión RAW conocida.", "LightSeeAI",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }

        await OpenAsync(first);
    }
}
