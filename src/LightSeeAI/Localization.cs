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
    Swedish = 2,
}

/// <summary>
/// Textos de la interfaz en inglés, español y sueco. El inglés es el idioma por
/// defecto; la elección se guarda en settings.ini, al lado del catálogo.
/// </summary>
public sealed class Localization : INotifyPropertyChanged
{
    private static readonly Dictionary<string, (string En, string Es, string Sv)> Map = new(StringComparer.Ordinal)
    {
        // Barra de arriba.
        ["Title"] = ("LightSeeAI — photo catalog", "LightSeeAI — catálogo", "LightSeeAI — fotokatalog"),
        ["OpenFolder"] = ("Open folder…", "Abrir carpeta…", "Öppna mapp…"),
        ["Tip_OpenFolder"] = ("Index a folder of photos", "Indexar una carpeta de fotos", "Indexera en mapp med foton"),
        ["OpenRaw"] = ("Open RAW…", "Abrir RAW…", "Öppna RAW…"),
        ["Tip_OpenRaw"] = ("Open one photo (Ctrl+O)", "Abrir una foto (Ctrl+O)", "Öppna ett foto (Ctrl+O)"),
        ["Backup"] = ("Backup", "Copia", "Säkerhetskopia"),
        ["Tip_Backup"] = (
            "Save a backup copy of the catalog",
            "Guardar una copia de seguridad del catálogo",
            "Spara en säkerhetskopia av katalogen"),
        ["Check"] = ("Check", "Revisar", "Kontrollera"),
        ["Tip_Check"] = (
            "Check the catalog integrity",
            "Revisar la integridad del catálogo",
            "Kontrollera katalogens integritet"),
        ["ExportSel"] = ("Export…", "Exportar…", "Exportera…"),
        ["Tip_ExportSel"] = (
            "Export the selection to JPEG with its settings",
            "Exportar la selección a JPEG con sus ajustes",
            "Exportera urvalet till JPEG med sina inställningar"),
        ["Rename"] = ("Rename…", "Renombrar…", "Byt namn…"),
        ["Tip_Rename"] = (
            "Rename the selection with a base name and a number",
            "Renombrar la selección con un nombre base y un número",
            "Byt namn på urvalet med ett basnamn och ett nummer"),
        ["Help"] = ("Help", "Ayuda", "Hjälp"),
        ["Tip_Help"] = ("See the error log folder", "Ver la carpeta del registro de errores", "Visa mappen för felloggen"),
        ["Grid"] = ("Grid", "Contactos", "Rutnät"),
        ["Tip_Grid"] = ("Grid view", "Vista de contactos", "Rutnätsvy"),
        ["Photo"] = ("Photo", "Foto", "Foto"),
        ["Tip_Photo"] = ("Single photo", "Foto única", "Ett foto"),
        ["Filmstrip"] = ("Filmstrip", "Carrusel", "Filmremsa"),
        ["Tip_Filmstrip"] = (
            "Show the photos in a strip at the bottom",
            "Ver las fotos en una tira abajo",
            "Visa fotona i en remsa längst ner"),
        ["Fit"] = ("Fit", "Ajustar", "Anpassa"),
        ["Tip_Fit"] = ("Fit to window (F)", "Ajustar a la ventana (F)", "Anpassa till fönstret (F)"),
        ["Tip_Actual"] = (
            "One image pixel per screen pixel (1)",
            "Un píxel de imagen por píxel de pantalla (1)",
            "En bildpixel per skärmpixel (1)"),
        ["ColorManaged"] = ("Color managed", "Color administrado", "Färghantering"),
        ["Tip_ColorManaged"] = (
            "Convert to the monitor ICC profile",
            "Convierte al perfil ICC del monitor",
            "Konvertera till skärmens ICC-profil"),
        ["Language"] = ("Language", "Idioma", "Språk"),
        ["Tip_Language"] = ("Change the language", "Cambiar el idioma", "Byt språk"),

        // Filtros.
        ["Search"] = ("Search", "Buscar", "Sök"),
        ["Tip_Search"] = (
            "Filter by keyword and file name as you type",
            "Filtra por palabra clave y nombre de archivo mientras escribes",
            "Filtrera på nyckelord och filnamn medan du skriver"),
        ["Stars"] = ("Stars", "Estrellas", "Stjärnor"),
        ["Tip_Stars"] = ("Filter by stars", "Filtrar por estrellas", "Filtrera på stjärnor"),
        ["All"] = ("Any", "Todas", "Alla"),
        ["Rating1"] = ("1 or more", "1 o más", "1 eller fler"),
        ["Rating2"] = ("2 or more", "2 o más", "2 eller fler"),
        ["Rating3"] = ("3 or more", "3 o más", "3 eller fler"),
        ["Rating4"] = ("4 or more", "4 o más", "4 eller fler"),
        ["Color"] = ("Color", "Color", "Färg"),
        ["Tip_ColorFilter"] = ("Filter by color label", "Filtrar por color de etiqueta", "Filtrera på färgetikett"),
        ["Keyword"] = ("Keyword", "Palabra clave", "Nyckelord"),
        ["Tip_KeywordFilter"] = ("Filter by keyword", "Filtrar por palabra clave", "Filtrera på nyckelord"),
        ["ClearFilters"] = ("Clear filters", "Quitar filtros", "Rensa filter"),
        ["Keywords"] = ("Keywords:", "Palabras clave:", "Nyckelord:"),
        ["Tip_Keywords"] = (
            "Keywords of the photo or the selection, separated by commas. With several photos they add up. Enter to save.",
            "Palabras clave de la foto o de la selección, separadas por comas. Con varias fotos, se suman. Enter para guardar.",
            "Nyckelord för fotot eller urvalet, åtskilda med kommatecken. Med flera foton läggs de till. Enter för att spara."),
        ["SuggestAi"] = ("Suggest with AI", "Sugerir IA", "Föreslå med AI"),
        ["Tip_SuggestAi"] = (
            "Suggest keywords for the main photo. It runs on your computer and the model is included.",
            "Sugiere palabras clave de la foto principal. Corre en tu equipo; el modelo ya viene incluido.",
            "Föreslår nyckelord för huvudfotot. Det körs på datorn och modellen ingår."),

        // Barra de aviso y fichas.
        ["Close"] = ("Close", "Cerrar", "Stäng"),
        ["MissingOne"] = (
            "1 photo is missing from disk. Click it to see the list.",
            "Falta 1 foto en el disco. Haz clic para ver la lista.",
            "1 foto saknas på disken. Klicka för att se listan."),
        ["MissingMany"] = (
            "{0} photos are missing from disk. Click to see the list.",
            "Faltan {0} fotos en el disco. Haz clic para ver la lista.",
            "{0} foton saknas på disken. Klicka för att se listan."),
        ["MissingGoneOne"] = (
            "1 photo is no longer in the folder. It was removed from the catalog.",
            "1 foto ya no está en la carpeta. Se quitó del catálogo.",
            "1 foto finns inte längre i mappen. Det togs bort från katalogen."),
        ["MissingGoneMany"] = (
            "{0} photos are no longer in the folder. They were removed from the catalog.",
            "{0} fotos ya no están en la carpeta. Se quitaron del catálogo.",
            "{0} foton finns inte längre i mappen. De togs bort från katalogen."),
        ["MoreNames"] = ("… and {0} more", "… y {0} más", "… och {0} till"),
        ["HintNoPhotos"] = (
            "The folder has no supported photos",
            "La carpeta no tiene fotos compatibles",
            "Mappen har inga foton som stöds"),
        ["HintFiltered"] = ("No photo matches the filter", "Ninguna foto cumple el filtro", "Inget foto matchar filtret"),
        ["OpenFolderTitle"] = ("Open a folder of photos", "Abrir carpeta de fotos", "Öppna en mapp med foton"),
        ["Indexed"] = ("indexed in {0} s", "indexado en {0} s", "indexerat på {0} s"),
        ["CacheCount"] = ("cache {0}", "caché {0}", "cache {0}"),
        ["FailedCount"] = ("failed {0}", "fallos {0}", "misslyckade {0}"),
        ["Color_red"] = ("Red", "Rojo", "Röd"),
        ["Color_yellow"] = ("Yellow", "Amarillo", "Gul"),
        ["Color_green"] = ("Green", "Verde", "Grön"),
        ["Color_blue"] = ("Blue", "Azul", "Blå"),
        ["Color_purple"] = ("Purple", "Violeta", "Lila"),
        ["Tip_StarsTile"] = (
            "Click a star to rate (keys 1 to 5)",
            "Clic en una estrella para puntuar (teclas 1 a 5)",
            "Klicka på en stjärna för att betygsätta (tangenter 1 till 5)"),
        ["Tip_ColorStrip"] = (
            "Color label: click to change",
            "Color de etiqueta: clic para cambiar",
            "Färgetikett: klicka för att ändra"),

        // Panel de revelado.
        ["Develop"] = ("Develop", "Revelado", "Framkallning"),
        ["Exposure"] = ("Exposure", "Exposición", "Exponering"),
        ["Temperature"] = ("Temperature", "Temperatura", "Temperatur"),
        ["Tint"] = ("Tint", "Matiz", "Toning"),
        ["Saturation"] = ("Saturation", "Saturación", "Mättnad"),
        ["Curve"] = ("Curve", "Curva", "Kurva"),
        ["CurveHint"] = (
            "Drag a point. Click adds, right click removes.",
            "Arrastra un punto. Clic agrega, clic derecho quita.",
            "Dra en punkt. Klick lägger till, högerklick tar bort."),
        ["CopyDevelop"] = ("Copy settings", "Copiar ajustes", "Kopiera inställningar"),
        ["Tip_CopyDevelop"] = (
            "Save this photo's settings to paste them into another",
            "Guarda los ajustes de esta foto para pegarlos en otra",
            "Spara fotots inställningar för att klistra in dem i ett annat"),
        ["PasteDevelop"] = ("Paste settings", "Pegar ajustes", "Klistra in inställningar"),
        ["Tip_PasteDevelop"] = (
            "Apply the copied settings to this photo",
            "Pone en esta foto los ajustes copiados",
            "Lägg de kopierade inställningarna på det här fotot"),
        ["ApplyDevelop"] = ("Apply to selection", "A toda la selección", "Till hela urvalet"),
        ["Tip_ApplyDevelop"] = (
            "Apply this photo's settings to every selected photo",
            "Pone los ajustes de esta foto en todas las fotos elegidas",
            "Lägg fotots inställningar på alla valda foton"),
        ["Reset"] = ("Reset", "Restablecer", "Återställ"),
        ["ExportJpeg"] = ("Export JPEG…", "Exportar JPEG…", "Exportera JPEG…"),
        ["ExportTitle"] = ("Export JPEG", "Exportar JPEG", "Exportera JPEG"),
        ["ExportSelTitle"] = ("Export the selection to…", "Exportar la selección a…", "Exportera urvalet till…"),
        ["ExportExistsTitle"] = ("File already exists", "El archivo ya existe", "Filen finns redan"),
        ["Msg_ExportExistsOne"] = ("“{0}” already exists.", "Ya existe «{0}».", "”{0}” finns redan."),
        ["ExportKeepBoth"] = ("Keep both", "Conservar las dos", "Behåll båda"),
        ["ExportReplace"] = ("Replace", "Reemplazar", "Ersätt"),
        ["ExportKeepBothHint"] = (
            "Keep both saves the new photo as:",
            "Conservar las dos guarda la foto nueva como:",
            "Behåll båda sparar det nya fotot som:"),
        ["ExportReplaceHint"] = (
            "Replace overwrites the old file.",
            "Reemplazar pisa el archivo viejo.",
            "Ersätt skriver över den gamla filen."),
        ["DevelopNoteDefault"] = (
            "Preview at screen size. The JPEG is exported at full size.",
            "Vista previa a tamaño de pantalla. El JPEG se exporta a tamaño completo.",
            "Förhandsvisning i skärmstorlek. JPEG exporteras i full storlek."),

        ["GridHint"] = (
            "Open a folder with “Open folder…” or drop it here",
            "Abre una carpeta con «Abrir carpeta…» o arrástrala aquí",
            "Öppna en mapp med ”Öppna mapp…” eller släpp den här"),
        ["AiTitle"] = ("AI suggestions (in English)", "Sugerencias de la IA (en inglés)", "AI-förslag (på engelska)"),
        ["AiAddAll"] = ("Add all", "Agregar todas", "Lägg till alla"),

        // Barra de estado.
        ["NoFolder"] = ("No folder", "Ninguna carpeta", "Ingen mapp"),
        ["ColorLabel"] = ("Color", "Color", "Färg"),
        ["Tip_Red"] = ("Red for the selection", "Rojo para la selección", "Röd för urvalet"),
        ["Tip_Yellow"] = ("Yellow for the selection", "Amarillo para la selección", "Gul för urvalet"),
        ["Tip_Green"] = ("Green for the selection", "Verde para la selección", "Grön för urvalet"),
        ["Tip_Blue"] = ("Blue for the selection", "Azul para la selección", "Blå för urvalet"),
        ["Tip_Purple"] = ("Purple for the selection", "Violeta para la selección", "Lila för urvalet"),
        ["Tip_NoColor"] = ("No color for the selection", "Sin color para la selección", "Ingen färg för urvalet"),
        ["Cancel"] = ("Cancel", "Cancelar", "Avbryt"),
        ["Opening"] = ("Opening…", "Abriendo…", "Öppnar…"),

        // Textos con números.
        ["PhotoCount"] = ("{0} photos", "{0} fotos", "{0} foton"),
        ["PhotoCountFiltered"] = ("{0} of {1} photos", "{0} de {1} fotos", "{0} av {1} foton"),
        ["SelectedCount"] = ("{0} selected", "{0} seleccionadas", "{0} valda"),
        ["Indexing"] = ("Indexing {0}/{1}", "Indexando {0}/{1}", "Indexerar {0}/{1}"),
        ["Canceling"] = ("Canceling…", "Cancelando…", "Avbryter…"),
        ["Exporting"] = ("Exporting {0}/{1}", "Exportando {0}/{1}", "Exporterar {0}/{1}"),
        ["ExportingNote"] = ("Exporting…", "Exportando…", "Exporterar…"),
        ["ExportSummary"] = (
            "Exported {0} of {1} in {2} s.",
            "Exportadas {0} de {1} en {2} s.",
            "Exporterade {0} av {1} på {2} s."),
        ["ExportFailedCount"] = ("{0} failed.\n\n{1}", "Fallaron {0}.\n\n{1}", "{0} misslyckades.\n\n{1}"),

        // Notas del revelado.
        ["NotePreview"] = ("Preview {0}×{1} · {2} ms", "Vista previa {0}×{1} · {2} ms", "Förhandsvisning {0}×{1} · {2} ms"),
        ["NoteCopied"] = (
            "Settings copied. Open another photo and use “Paste settings”.",
            "Ajustes copiados. Abre otra foto y usa «Pegar ajustes».",
            "Inställningarna kopierade. Öppna ett annat foto och använd ”Klistra in inställningar”."),
        ["NotePasted"] = (
            "Settings pasted from the copied photo.",
            "Ajustes pegados desde la foto copiada.",
            "Inställningarna inklistrade från det kopierade fotot."),
        ["NoteApplied"] = (
            "Settings applied to {0} photos.",
            "Ajustes aplicados a {0} fotos.",
            "Inställningarna lades på {0} foton."),
        ["NoteAppliedSome"] = (
            "Settings applied to {0} of {1}; {2} failed.",
            "Ajustes aplicados a {0} de {1}; {2} fallaron.",
            "Inställningarna lades på {0} av {1}; {2} misslyckades."),
        ["NoteApplyNeedTwo"] = (
            "Pick two or more photos to apply the settings.",
            "Elige dos o más fotos para aplicar los ajustes.",
            "Välj två eller fler foton för att lägga på inställningarna."),
        ["NoteExported"] = ("Exported {0} in {1} s", "Exportado {0} en {1} s", "Exporterade {0} på {1} s"),
        ["NoteExportFailed"] = ("Could not export.", "No se pudo exportar.", "Kunde inte exportera."),

        // Notas de la IA.
        ["NotePreparingModel"] = ("Preparing the model…", "Preparando el modelo…", "Förbereder modellen…"),
        ["NoteDownloading"] = ("Downloading the model… {0}", "Descargando el modelo… {0}", "Laddar ner modellen… {0}"),
        ["NoteModelFailed"] = ("The model could not be prepared.", "No se pudo preparar el modelo.", "Modellen kunde inte förberedas."),
        ["NoteAnalyzing"] = ("Analyzing {0}…", "Analizando {0}…", "Analyserar {0}…"),
        ["NoteNoTags"] = ("No suggestions.", "Sin sugerencias.", "Inga förslag."),
        ["NoteTagsHint"] = (
            "“Add all” adds them to the keywords of the selection.",
            "«Agregar todas» las suma a las palabras clave de la selección.",
            "”Lägg till alla” lägger dem till urvalets nyckelord."),
        ["NoteAnalyzeFailed"] = ("Could not analyze. {0}", "No se pudo analizar. {0}", "Kunde inte analysera. {0}"),

        // Mensajes.
        ["Msg_NoFolder"] = ("That folder does not exist:\n{0}", "No existe la carpeta:\n{0}", "Mappen finns inte:\n{0}"),
        ["Msg_ReadFolder"] = ("The folder could not be read.\n\n{0}", "No se pudo leer la carpeta.\n\n{0}", "Mappen kunde inte läsas.\n\n{0}"),
        ["Msg_NoPhotos"] = ("The folder has no supported photos.", "La carpeta no tiene fotos compatibles.", "Mappen har inga foton som stöds."),
        ["Msg_NoFile"] = ("That file does not exist:\n{0}", "No existe el archivo:\n{0}", "Filen finns inte:\n{0}"),
        ["Msg_OpenFile"] = ("The file could not be opened.\n\n{0}", "No se pudo abrir el archivo.\n\n{0}", "Filen kunde inte öppnas.\n\n{0}"),
        ["Msg_ExportOne"] = ("The photo could not be exported.\n\n{0}", "No se pudo exportar la foto.\n\n{0}", "Fotot kunde inte exporteras.\n\n{0}"),
        ["Msg_PickPhotos"] = ("Pick one or more photos first.", "Elige primero una o más fotos.", "Välj ett eller fler foton först."),
        ["Msg_PickPhoto"] = ("Pick a photo first.", "Elige una foto primero.", "Välj ett foto först."),
        ["Msg_RenameConflict"] = ("“{0}” already exists.\n\nPick another name.", "Ya existe «{0}».\n\nElige otro nombre.", "”{0}” finns redan.\n\nVälj ett annat namn."),
        ["Msg_RenamePartial"] = ("Renamed {0} of {1}.\n\n{2}", "Se renombraron {0} de {1}.\n\n{2}", "Bytte namn på {0} av {1}.\n\n{2}"),
        ["Msg_ConfirmApply"] = (
            "The settings of {0} photos will be replaced by this one.\n\nContinue?",
            "Se reemplazan los ajustes de {0} fotos por los de esta.\n\n¿Seguir?",
            "Inställningarna för {0} foton ersätts med det här fotots.\n\nFortsätt?"),
        ["Msg_ApplyTitle"] = ("Apply to selection", "Aplicar a toda la selección", "Lägg på hela urvalet"),
        ["Msg_Help"] = (
            "LightSeeAI — local catalog and develop.\n\nError log:\n{0}\n\nIf something fails, attach that file to the problem report.",
            "LightSeeAI — catálogo y revelado local.\n\nRegistro de errores:\n{0}\n\nSi algo falla, adjunta ese archivo al informe del problema.",
            "LightSeeAI — lokal katalog och framkallning.\n\nFellogg:\n{0}\n\nOm något går fel, bifoga filen till felrapporten."),
        ["Msg_CatalogProblem"] = (
            "The catalog has a problem:\n\n{0}\n\nThere are backups in:\n{1}",
            "El catálogo tiene un problema:\n\n{0}\n\nHay copias de seguridad en:\n{1}",
            "Katalogen har ett problem:\n\n{0}\n\nDet finns säkerhetskopior i:\n{1}"),
        ["Msg_CatalogHealthy"] = ("The catalog is fine.", "El catálogo está sano.", "Katalogen är frisk."),
        ["Msg_CatalogRestore"] = (
            "The catalog has a problem:\n\n{0}\n\nRestore a copy from:\n{1}",
            "El catálogo tiene un problema:\n\n{0}\n\nRestaura una copia de:\n{1}",
            "Katalogen har ett problem:\n\n{0}\n\nÅterställ en kopia från:\n{1}"),
        ["Msg_BackupTitle"] = ("Backup", "Copia de seguridad", "Säkerhetskopia"),
        ["Msg_BackupDone"] = ("Backup saved in:\n{0}", "Copia guardada en:\n{0}", "Säkerhetskopia sparad i:\n{0}"),
        ["Msg_BackupFailed"] = ("The backup failed.\n\n{0}", "No se pudo hacer la copia.\n\n{0}", "Säkerhetskopian misslyckades.\n\n{0}"),
        ["Msg_CatalogFailed"] = (
            "The catalog could not be checked.\n\n{0}",
            "No se pudo revisar el catálogo.\n\n{0}",
            "Katalogen kunde inte kontrolleras.\n\n{0}"),

        // Diálogo de renombrar.
        ["RenameTitleOne"] = ("Rename 1 photo", "Renombrar 1 foto", "Byt namn på 1 foto"),
        ["RenameTitleMany"] = ("Rename {0} photos", "Renombrar {0} fotos", "Byt namn på {0} foton"),
        ["BaseName"] = ("Base name", "Nombre base", "Basnamn"),
        ["StartNumber"] = ("First number", "Número inicial", "Första numret"),
        ["PreviewOne"] = ("Becomes: {0}", "Queda: {0}", "Blir: {0}"),
        ["PreviewMany"] = ("First: {0}\nLast: {1}", "Primera: {0}\nÚltima: {1}", "Första: {0}\nSista: {1}"),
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

            if (text.Contains("language=sv", StringComparison.OrdinalIgnoreCase))
            {
                Current.Language = UiLanguage.Swedish;
            }
            else if (text.Contains("language=es", StringComparison.OrdinalIgnoreCase))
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

            string code = language switch
            {
                UiLanguage.Spanish => "es",
                UiLanguage.Swedish => "sv",
                _ => "en",
            };

            File.WriteAllText(SettingsPath, "language=" + code + "\n");
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine(ex);
        }
    }

    private static string Lookup(string key, UiLanguage language)
    {
        if (!Map.TryGetValue(key, out var pair)) return key;

        return language switch
        {
            UiLanguage.Spanish => pair.Es,
            UiLanguage.Swedish => pair.Sv,
            _ => pair.En,
        };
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
