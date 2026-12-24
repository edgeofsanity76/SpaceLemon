using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using static U;


/// The themes are one JSON file: theme, then rating, then the prompts for a character alone and for a whole scene. The app has no editor for it
public class ThemesInfo { public string file, trouble; public int count, character, scene; public List<string> ratings; }
public class ThemeIn { public string name; public bool @new; public List<string> ratings; public int character, scene; }
public class ThemesIn { public List<string> notes, others; public List<ThemeIn> themes; public string text; }

partial class Studio
{
    // ------------------------------------------------------------ in Create and Scene: which prompt of the theme
    string mSays = ""; bool mSaysOwn; List<string> says = new List<string>(); // mSays: "" is one at random for every picture
    string SaysKind => Scenic && mDuo == null ? "scene" : "character";
    async Task LoadSays(bool man)
    {
        says = mTheme == "" ? new List<string>() : (await Api.Get<Named>($"/api/theme?theme={Api.Enc(mTheme)}&rating={Api.Enc(mRating)}&kind={SaysKind}&man={(man ? 1 : 0)}")).names;
        if (!mSaysOwn && mSays != "" && !says.Contains(mSays)) mSays = "";
    }
    /// What goes to the engine: null is everything as in the picture that the form follows
    string SaysText() { if (mOutfit == "picture") return null; if (mSaysOwn && mSays.Trim() == "") throw new Problem("Write the prompt first, or choose one of the theme."); return mSays.Trim(); }
    FrameworkElement SaysField()
    {
        var box = new ContentControl { Focusable = false }; bool scene = SaysKind == "scene";
        string brief(string x) => x.Length > 58 ? x.Substring(0, 58).TrimEnd(' ', ',') + "..." : x;
        void draw()
        {
            var all = new List<(string, string)>(); if (mVer != null || mGen != null) all.Add(("picture", "As in this picture")); all.Add(("auto", says.Count > 1 ? $"At random: another one every time ({says.Count})" : "The one of the theme")); all.AddRange(says.Select((x, i) => ("p" + i, brief(x)))); all.Add(("own", "Write my own"));
            string now = mOutfit == "picture" ? "picture" : mSaysOwn ? "own" : mSays != "" ? "p" + says.IndexOf(mSays) : "auto";
            var pick = Pick(all, now, v =>
            {
                if (v == now) return; string before = now == "own" ? mSays : now == "auto" || now == "picture" ? "" : mSays; bool was = mOutfit == "picture";
                mOutfit = v == "picture" ? "picture" : "auto"; mSaysOwn = v == "own"; mSays = v == "own" ? before : v.StartsWith("p") && v != "picture" ? says[int.Parse(v.Substring(1))] : ""; if (was) Back = "auto";
                if (was || v == "picture") Render(); else draw();
            }, "Prompt");
            box.Content = Col(6, Field("Prompt", pick, scene ? "What they wear and do, and where they are. These come from the theme. The character's own tags are added by the app" : "What they wear and do. These come from the theme. The character's own tags and the white background are added by the app"),
                now == "own" ? Field("Your prompt", TagArea(mSays, 4, v => mSays = v, scene ? "For example: red coat, walking, smile, snowy street, night" : "For example: red coat, black boots, walking, smile"), "Only the clothes, what they do" + (scene ? ", the place and the light" : "") + ". How the character looks is added by the app") : now.StartsWith("p") && now != "picture" ? Soft(mSays) : null,
                says.Count == 0 && now == "auto" ? Note($"This theme has no {(scene ? "scene" : "character")} prompt for {Rated(mRating)}. Write your own, or choose another theme or rating.", "bad") : null);
        }
        draw(); return box;
    }
    /// The light, and how much of the picture the character takes, for the scenes of a theme
    FrameworkElement SceneLook() => Row(Field("Light and weather", Pick(Lights, Light, v => Light = v, "Light and weather")), Field("Character", Pick(Shots, Shot, v => Shot = v, "How much of the character"), "How much of the picture the character takes"));

    // ------------------------------------------------------------ in Advanced: the file itself
    ThemesInfo themesInfo;
    async Task LoadThemesInfo() => themesInfo = await Api.Get<ThemesInfo>("/api/theme-file");
    object[] ThemesBox()
    {
        var x = themesInfo; bool own = x.file != ""; string counts = $"{Many(x.count, "theme")} with {Many(x.character, "character prompt")} and {Many(x.scene, "scene prompt")}. Ratings: {string.Join(", ", x.ratings.Select(x_ => Rated(x_)))}.";
        var back = !own ? null : B(T("Standard themes"), async () => { if (!Dialog.Sure("Use the themes that come with the app again? Your own theme file moves to the folder data\\removed.", "Use these")) return; await Api.Do("/api/theme-file/reset"); await NewThemes("The app uses its own themes again."); }, "", "Uses the themes that come with the app. Your own file is kept in data\\removed");
        return new object[] { H3("Themes"), Soft("The themes are one text file: theme, then rating, then prompts for a character alone and prompts for a whole scene. The app adds the character, the quality words and the background itself."), T(counts), Soft(own ? "You use your own file: themes.json in the prompts folder." : "You use the themes that come with the app."),
            x.trouble == "" ? null : Note("The theme file can't be used, so the last good one still counts. " + x.trouble, "bad"),
            Bar(B("Open theme file", async () => { await Api.Do("/api/theme-file/open"); await LoadThemesInfo(); Render(); Toast("Save the file when you are done. The app uses the changes at once."); }, "", "Opens the file in your text editor. The first time, the app makes a copy of its own themes for you"), B(T("Import themes"), ImportThemes, "", "Takes the themes from a JSON file"), B(T("Export themes"), ExportThemes, "", "Saves all themes, or the ones you choose, as a JSON file"), back) };
    }
    async Task NewThemes(string say) { foreach (var k in forms.Keys.Where(k => k.StartsWith("make:") || k.StartsWith("scene:")).ToList()) forms.Remove(k); cuts.Clear(); await LoadFolders(); await LoadThemesInfo(); Render(); Toast(say); }
    /// All themes, or the ones that are ticked
    async Task ExportThemes()
    {
        var all = Themes.Keys.ToList(); var on = new HashSet<string>(all); bool go = false; var list = new WrapPanel(); var foot = new ContentControl { Focusable = false };
        new Dialog("Export themes", d =>
        {
            void ready() => foot.Content = Bar(B(on.Count == all.Count ? "Export all" : $"Export {on.Count}", () => { go = true; d.Close(); }, "main", "Choose where the file goes", on.Count > 0), B("Cancel", () => d.Close()));
            void fill() { list.Children.Clear(); foreach (var n in all) { var t = Tick(n.Replace('_', ' '), on.Contains(n), v => { if (v) on.Add(n); else on.Remove(n); ready(); }); t.Width = 156; t.Margin = new Thickness(0, 3, 4, 3); list.Children.Add(t); } ready(); }
            fill(); var scroll = Scroll(list); scroll.MaxHeight = 420;
            return Col(12, Soft("The file has the prompts of these themes, for all their ratings. You can edit it and import it again."), Bar(B("All", () => { on.UnionWith(all); fill(); }), B("None", () => { on.Clear(); fill(); })), scroll, foot);
        }, 540).ShowDialog();
        if (!go) return;
        var got = await Api.Get<ThemesIn>("/api/theme-file/text" + (on.Count == all.Count ? "" : "?" + string.Join("&", on.Select(n => "name=" + Api.Enc(n)))));
        var o = new Microsoft.Win32.SaveFileDialog { Filter = "JSON file|*.json", Title = "Export themes", FileName = on.Count == 1 ? on.First() + ".json" : $"themes {DateTime.Now:yyyy-MM-dd}.json", InitialDirectory = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments) }; if (o.ShowDialog(this) != true) return;
        try { File.WriteAllText(o.FileName, got.text, new System.Text.UTF8Encoding(false)); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { throw new Problem("The file could not be saved there: " + e.Message); }
        Toast($"{Many(on.Count, "theme")} exported.");
    }
    async Task ImportThemes()
    {
        var o = new Microsoft.Win32.OpenFileDialog { Filter = "JSON files|*.json", Title = "Choose a file with themes" }; if (o.ShowDialog(this) != true) return; string text;
        try { text = File.ReadAllText(o.FileName); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { throw new Problem("The file could not be opened: " + e.Message); }
        var got = await Api.Post<ThemesIn>("/api/theme-file", new { text }); bool go = false, only = false;
        var list = Scroll(Col(6, got.themes.Select(x => (object)Col(1, T(x.name.Replace('_', ' ') + (x.@new ? " (new)" : ""), "text", 14, true), Soft($"{string.Join(", ", x.ratings.Select(x_ => Rated(x_)))}. {Many(x.character, "character prompt")}, {Many(x.scene, "scene prompt")}"))).ToArray())); list.MaxHeight = 380;
        new Dialog("Import themes", d => Col(14, T($"This file has {Many(got.themes.Count, "theme")}. A theme with the same name is replaced. The old file goes to the folder data\\removed."), list, got.notes.Count == 0 ? null : Note(string.Join(" ", got.notes)),
            got.others.Count == 0 ? null : Tick(got.others.Count == 1 ? "Remove the other theme, which is not in the file" : $"Remove the {got.others.Count} other themes, which are not in the file", false, v => only = v, string.Join(", ", got.others)),
            Bar(B("Import", () => { go = true; d.Close(); }, "main", "Uses these themes from now on"), B("Cancel", () => d.Close()))), 520).ShowDialog();
        if (!go) return; await Api.Post<ThemesIn>("/api/theme-file", new { text, go = true, merge = !only }); await NewThemes("The themes are imported.");
    }
}
