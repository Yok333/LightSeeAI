// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 LightSeeAI contributors

using System.ComponentModel;
using System.Globalization;
using System.IO;
using System.Windows.Data;
using System.Windows.Markup;

namespace LightSeeAI;

/// <summary>Idioma de la interfaz.</summary>
public enum UiLanguage
{
    English = 0,
    Spanish = 1,
}

/// <summary>
/// Textos de la interfaz en inglés y en español. El inglés es el idioma por
/// defecto; la elección se guarda en settings.ini, al lado del catálogo.
/// </summary>
public sealed class Localization : INotifyPropertyChanged
{
    private static readonly Dictionary<string, (string En, string Es)> Map = new(StringComparer.Ordinal)
    {
        // Barra de arriba.
        ["Title"] = ("LightSeeAI — photo catalog", "LightSeeAI — catálogo"),
        ["OpenFolder"] = ("Open folder…", "Abrir carpeta…"),
        ["Tip_OpenFolder"] = ("Index a folder of photos", "Indexar una carpeta de fotos"),
        ["OpenRaw"] = ("Open RAW…", "Abrir RAW…"),
        ["Tip_OpenRaw"] = ("Open one photo (Ctrl+O)", "Abrir una foto (Ctrl+O)"),
        ["Backup"] = ("Backup", "Copia"),
        ["Tip_Backup"] = ("Save a backup copy of the catalog", "Guardar una copia de seguridad del catálogo"),
        ["Check"] = ("Check", "Revisar"),
        ["Tip_Check"] = ("Check the catalog integrity", "Revisar la integridad del catálogo"),
        ["ExportSel"] = ("Export…", "Exportar…"),
        ["Tip_ExportSel"] = ("Export the selection to JPEG with its settings", "Exportar la selección a JPEG con sus ajustes"),
        ["Rename"] = ("Rename…", "Renombrar…"),
        ["Tip_Rename"] = ("Rename the selection with a base name and a number", "Renombrar la selección con un nombre base y un número"),
        ["Help"] = ("Help", "Ayuda"),
        ["Tip_Help"] = ("See the error log folder", "Ver la carpeta del registro de errores"),
        ["Grid"] = ("Grid", "Contactos"),
        ["Tip_Grid"] = ("Grid view", "Vista de contactos"),
        ["Photo"] = ("Photo", "Foto"),
        ["Tip_Photo"] = ("Single photo", "Foto única"),
        ["Fit"] = ("Fit", "Ajustar"),
        ["Tip_Fit"] = ("Fit to window (F)", "Ajustar a la ventana (F)"),
        ["Tip_Actual"] = ("One image pixel per screen pixel (1)", "Un píxel de imagen por píxel de pantalla (1)"),
        ["ColorManaged"] = ("Color managed", "Color administrado"),
        ["Tip_ColorManaged"] = ("Convert to the monitor ICC profile", "Convierte al perfil ICC del monitor"),
        ["Language"] = ("Language", "Idioma"),
        ["Tip_Language"] = ("Change the language", "Cambiar el idioma"),

        // Filtros.
        ["Search"] = ("Search", "Buscar"),
        ["Tip_Search"] = ("Filter by keyword and file name as you type", "Filtra por palabra clave y nombre de archivo mientras escribes"),
        ["Stars"] = ("Stars", "Estrellas"),
        ["Tip_Stars"] = ("Filter by stars", "Filtrar por estrellas"),
        ["All"] = ("Any", "Todas"),
        ["Rating1"] = ("1 or more", "1 o más"),
        ["Rating2"] = ("2 or more", "2 o más"),
        ["Rating3"] = ("3 or more", "3 o más"),
        ["Rating4"] = ("4 or more", "4 o más"),
        ["Color"] = ("Color", "Color"),
        ["Tip_ColorFilter"] = ("Filter by color label", "Filtrar por color de etiqueta"),
        ["Keyword"] = ("Keyword", "Palabra clave"),
        ["Tip_KeywordFilter"] = ("Filter by keyword", "Filtrar por palabra clave"),
        ["ClearFilters"] = ("Clear filters", "Quitar filtros"),
        ["Keywords"] = ("Keywords:", "Palabras clave:"),
        ["Tip_Keywords"] = (
            "Keywords of the photo or the selection, separated by commas. With several photos they add up. Enter to save.",
            "Palabras clave de la foto o de la selección, separadas por comas. Con varias fotos, se suman. Enter para guardar."),
        ["SuggestAi"] = ("Suggest with AI", "Sugerir IA"),
        ["Tip_SuggestAi"] = (
            "Suggest keywords for the main photo. It runs on your computer and the model is included.",
            "Sugiere palabras clave de la foto principal. Corre en tu equipo; el modelo ya viene incluido."),

        // Barra de aviso y fichas.
        ["Close"] = ("Close", "Cerrar"),
        ["MissingOne"] = ("1 photo is missing from disk. Click it to see the list.", "Falta 1 foto en el disco. Haz clic para ver la lista."),
        ["MissingMany"] = ("{0} photos are missing from disk. Click to see the list.", "Faltan {0} fotos en el disco. Haz clic para ver la lista."),
        ["MissingGoneOne"] = ("1 photo is no longer in the folder. It was removed from the catalog.", "1 foto ya no está en la carpeta. Se quitó del catálogo."),
        ["MissingGoneMany"] = ("{0} photos are no longer in the folder. They were removed from the catalog.", "{0} fotos ya no están en la carpeta. Se quitaron del catálogo."),
        ["MoreNames"] = ("… and {0} more", "… y {0} más"),
        ["HintNoPhotos"] = ("The folder has no supported photos", "La carpeta no tiene fotos compatibles"),
        ["HintFiltered"] = ("No photo matches the filter", "Ninguna foto cumple el filtro"),
        ["OpenFolderTitle"] = ("Open a folder of photos", "Abrir carpeta de fotos"),
        ["Indexed"] = ("indexed in {0} s", "indexado en {0} s"),
        ["CacheCount"] = ("cache {0}", "caché {0}"),
        ["FailedCount"] = ("failed {0}", "fallos {0}"),
        ["Color_red"] = ("Red", "Rojo"),
        ["Color_yellow"] = ("Yellow", "Amarillo"),
        ["Color_green"] = ("Green", "Verde"),
        ["Color_blue"] = ("Blue", "Azul"),
        ["Color_purple"] = ("Purple", "Violeta"),
        ["Tip_StarsTile"] = ("Click a star to rate (keys 1 to 5)", "Clic en una estrella para puntuar (teclas 1 a 5)"),
        ["Tip_ColorStrip"] = ("Color label: click to change", "Color de etiqueta: clic para cambiar"),

        // Panel de revelado.
        ["Develop"] = ("Develop", "Revelado"),
        ["Exposure"] = ("Exposure", "Exposición"),
        ["Temperature"] = ("Temperature", "Temperatura"),
        ["Tint"] = ("Tint", "Matiz"),
        ["Saturation"] = ("Saturation", "Saturación"),
        ["Curve"] = ("Curve", "Curva"),
        ["CurveHint"] = ("Drag a point. Click adds, right click removes.", "Arrastra un punto. Clic agrega, clic derecho quita."),
        ["CopyDevelop"] = ("Copy settings", "Copiar ajustes"),
        ["Tip_CopyDevelop"] = ("Save this photo's settings to paste them into another", "Guarda los ajustes de esta foto para pegarlos en otra"),
        ["PasteDevelop"] = ("Paste settings", "Pegar ajustes"),
        ["Tip_PasteDevelop"] = ("Apply the copied settings to this photo", "Pone en esta foto los ajustes copiados"),
        ["ApplyDevelop"] = ("Apply to selection", "A toda la selección"),
        ["Tip_ApplyDevelop"] = ("Apply this photo's settings to every selected photo", "Pone los ajustes de esta foto en todas las fotos elegidas"),
        ["Reset"] = ("Reset", "Restablecer"),
        ["ExportJpeg"] = ("Export JPEG…", "Exportar JPEG…"),
        ["DevelopNoteDefault"] = (
            "Preview at screen size. The JPEG is exported at full size.",
            "Vista previa a tamaño de pantalla. El JPEG se exporta a tamaño completo."),

        ["GridHint"] = ("Open a folder with “Open folder…” or drop it here", "Abre una carpeta con «Abrir carpeta…» o arrástrala aquí"),
        ["AiTitle"] = ("AI suggestions (in English)", "Sugerencias de la IA (en inglés)"),
        ["AiAddAll"] = ("Add all", "Agregar todas"),

        // Barra de estado.
        ["NoFolder"] = ("No folder", "Ninguna carpeta"),
        ["ColorLabel"] = ("Color", "Color"),
        ["Tip_Red"] = ("Red for the selection", "Rojo para la selección"),
        ["Tip_Yellow"] = ("Yellow for the selection", "Amarillo para la selección"),
        ["Tip_Green"] = ("Green for the selection", "Verde para la selección"),
        ["Tip_Blue"] = ("Blue for the selection", "Azul para la selección"),
        ["Tip_Purple"] = ("Purple for the selection", "Violeta para la selección"),
        ["Tip_NoColor"] = ("No color for the selection", "Sin color para la selección"),
        ["Cancel"] = ("Cancel", "Cancelar"),
        ["Opening"] = ("Opening…", "Abriendo…"),

        // Textos con números.
        ["PhotoCount"] = ("{0} photos", "{0} fotos"),
        ["PhotoCountFiltered"] = ("{0} of {1} photos", "{0} de {1} fotos"),
        ["SelectedCount"] = ("{0} selected", "{0} seleccionadas"),
        ["Indexing"] = ("Indexing {0}/{1}", "Indexando {0}/{1}"),
        ["Canceling"] = ("Canceling…", "Cancelando…"),
        ["Exporting"] = ("Exporting {0}/{1}", "Exportando {0}/{1}"),
        ["ExportingNote"] = ("Exporting…", "Exportando…"),
        ["ExportSummary"] = ("Exported {0} of {1} in {2} s.", "Exportadas {0} de {1} en {2} s."),
        ["ExportFailedCount"] = ("{0} failed.\n\n{1}", "Fallaron {0}.\n\n{1}"),

        // Notas del revelado.
        ["NotePreview"] = ("Preview {0}×{1} · {2} ms", "Vista previa {0}×{1} · {2} ms"),
        ["NoteCopied"] = ("Settings copied. Open another photo and use “Paste settings”.", "Ajustes copiados. Abre otra foto y usa «Pegar ajustes»."),
        ["NotePasted"] = ("Settings pasted from the copied photo.", "Ajustes pegados desde la foto copiada."),
        ["NoteApplied"] = ("Settings applied to {0} photos.", "Ajustes aplicados a {0} fotos."),
        ["NoteAppliedSome"] = ("Settings applied to {0} of {1}; {2} failed.", "Ajustes aplicados a {0} de {1}; {2} fallaron."),
        ["NoteApplyNeedTwo"] = ("Pick two or more photos to apply the settings.", "Elige dos o más fotos para aplicar los ajustes."),

        // Notas de la IA.
        ["NotePreparingModel"] = ("Preparing the model…", "Preparando el modelo…"),
        ["NoteDownloading"] = ("Downloading the model… {0}", "Descargando el modelo… {0}"),
        ["NoteModelFailed"] = ("The model could not be prepared.", "No se pudo preparar el modelo."),
        ["NoteAnalyzing"] = ("Analyzing {0}…", "Analizando {0}…"),
        ["NoteNoTags"] = ("No suggestions.", "Sin sugerencias."),
        ["NoteTagsHint"] = ("“Add all” adds them to the keywords of the selection.", "«Agregar todas» las suma a las palabras clave de la selección."),
        ["NoteAnalyzeFailed"] = ("Could not analyze. {0}", "No se pudo analizar. {0}"),

        // Mensajes.
        ["Msg_NoFolder"] = ("That folder does not exist:\n{0}", "No existe la carpeta:\n{0}"),
        ["Msg_ReadFolder"] = ("The folder could not be read.\n\n{0}", "No se pudo leer la carpeta.\n\n{0}"),
        ["Msg_NoPhotos"] = ("The folder has no supported photos.", "La carpeta no tiene fotos compatibles."),
        ["Msg_NoFile"] = ("That file does not exist:\n{0}", "No existe el archivo:\n{0}"),
        ["Msg_OpenFile"] = ("The file could not be opened.\n\n{0}", "No se pudo abrir el archivo.\n\n{0}"),
        ["Msg_ExportOne"] = ("The photo could not be exported.\n\n{0}", "No se pudo exportar la foto.\n\n{0}"),
        ["Msg_PickPhotos"] = ("Pick one or more photos first.", "Elige primero una o más fotos."),
        ["Msg_PickPhoto"] = ("Pick a photo first.", "Elige una foto primero."),
        ["Msg_RenameConflict"] = ("“{0}” already exists.\n\nPick another name.", "Ya existe «{0}».\n\nElige otro nombre."),
        ["Msg_RenamePartial"] = ("Renamed {0} of {1}.\n\n{2}", "Se renombraron {0} de {1}.\n\n{2}"),
        ["Msg_ConfirmApply"] = (
            "The settings of {0} photos will be replaced by this one.\n\nContinue?",
            "Se reemplazan los ajustes de {0} fotos por los de esta.\n\n¿Seguir?"),
        ["Msg_ApplyTitle"] = ("Apply to selection", "Aplicar a toda la selección"),
        ["Msg_Help"] = (
            "LightSeeAI — local catalog and develop.\n\nError log:\n{0}\n\nIf something fails, attach that file to the problem report.",
            "LightSeeAI — catálogo y revelado local.\n\nRegistro de errores:\n{0}\n\nSi algo falla, adjunta ese archivo al informe del problema."),
        ["Msg_CatalogProblem"] = (
            "The catalog has a problem:\n\n{0}\n\nThere are backups in:\n{1}",
            "El catálogo tiene un problema:\n\n{0}\n\nHay copias de seguridad en:\n{1}"),
        ["Msg_CatalogHealthy"] = ("The catalog is fine.", "El catálogo está sano."),
        ["Msg_CatalogRestore"] = (
            "The catalog has a problem:\n\n{0}\n\nRestore a copy from:\n{1}",
            "El catálogo tiene un problema:\n\n{0}\n\nRestaura una copia de:\n{1}"),
        ["NoteExported"] = ("Exported {0} in {1} s", "Exportado {0} en {1} s"),
        ["NoteExportFailed"] = ("Could not export.", "No se pudo exportar."),
        ["Msg_BackupTitle"] = ("Backup", "Copia de seguridad"),
        ["Msg_BackupDone"] = ("Backup saved in:\n{0}", "Copia guardada en:\n{0}"),
        ["Msg_BackupFailed"] = ("The backup failed.\n\n{0}", "No se pudo hacer la copia.\n\n{0}"),
        ["Msg_CatalogFailed"] = ("The catalog could not be checked.\n\n{0}", "No se pudo revisar el catálogo.\n\n{0}"),

        // Diálogo de renombrar.
        ["RenameTitleOne"] = ("Rename 1 photo", "Renombrar 1 foto"),
        ["RenameTitleMany"] = ("Rename {0} photos", "Renombrar {0} fotos"),
        ["BaseName"] = ("Base name", "Nombre base"),
        ["StartNumber"] = ("First number", "Número inicial"),
        ["PreviewOne"] = ("Becomes: {0}", "Queda: {0}"),
        ["PreviewMany"] = ("First: {0}\nLast: {1}", "Primera: {0}\nÚltima: {1}"),
    };

    public static Localization Current { get; } = new();

    private Localization()
    {
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    public UiLanguage Language { get; private set; } = UiLanguage.English;

    /// <summary>Texto de una clave en el idioma actual. Se usa desde XAML.</summary>
    public string this[string key] => Lookup(key, Language);

    /// <summary>Cambia el idioma y lo guarda. Los textos enlazados se actualizan solos.</summary>
    public void SetLanguage(UiLanguage language)
    {
        if (language == Language) return;

        Language = language;
        Save(language);

        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs("Item[]"));
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nameof(Language)));
    }

    /// <summary>Idioma del archivo, si ya se eligió uno; si no, inglés.</summary>
    public static void Load()
    {
        try
        {
            string path = SettingsPath;
            if (!File.Exists(path)) return;

            string text = File.ReadAllText(path);
            if (text.Contains("language=es", StringComparison.OrdinalIgnoreCase))
            {
                Current.Language = UiLanguage.Spanish;
            }
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine(ex);
        }
    }

    private static string SettingsPath => Path.Combine(App.DataFolder, "settings.ini");

    private static void Save(UiLanguage language)
    {
        try
        {
            Directory.CreateDirectory(App.DataFolder);
            File.WriteAllText(SettingsPath, "language=" + (language == UiLanguage.Spanish ? "es" : "en") + "\n");
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine(ex);
        }
    }

    private static string Lookup(string key, UiLanguage language)
    {
        if (!Map.TryGetValue(key, out var pair)) return key;

        return language == UiLanguage.Spanish ? pair.Es : pair.En;
    }
}

/// <summary>Atajos para el código: L.Get("Key") y L.Format("Key", valores).</summary>
public static class L
{
    public static string Get(string key) => Localization.Current[key];

    public static string Format(string key, params object?[] values)
        => string.Format(CultureInfo.CurrentCulture, Get(key), values);
}

/// <summary>Uso en XAML: Content="{loc:Loc OpenFolder}".</summary>
public sealed class LocExtension : MarkupExtension
{
    public LocExtension()
    {
    }

    public LocExtension(string key) => Key = key;

    public string Key { get; set; } = "";

    public override object ProvideValue(IServiceProvider serviceProvider)
    {
        var binding = new Binding("[" + Key + "]")
        {
            Source = Localization.Current,
            Mode = BindingMode.OneWay,
        };

        return binding.ProvideValue(serviceProvider);
    }
}
