// The Prompts tab: the themes, each with its ratings. A rating has a positive prompt, and tags to pick from. The negative prompt is the same for all, see Advanced.
using System; using System.Collections.Generic; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Controls.Primitives; using System.Windows.Input; using System.Windows.Media;
using static U;

public class RuleRow { public string name; public List<string> ratings; public bool own, @fixed; }
public class RuleList { public List<RuleRow> themes; public bool publisher; }
public class RuleTerm { public string text; public int level; public double force = 1; }
public class RuleGroup { public string key, name, tip; public bool on = true; public double rare; public List<RuleTerm> terms; }
public class RuleSet { public List<RuleGroup> groups; public string positive; public bool own, @fixed, publisher; }
public class ThemeChange { public string name, rating, part, what; public List<string> added, gone, moved, prompts; public bool other; }
public class ThemeFile { public string text; public List<ThemeChange> rows; public List<string> left, names, others, twice; }
public class RuleShares { public Dictionary<string, int> shares; }

partial class Studio
{
    static readonly string[] Often = { "", "Rarely", "Normal", "Regularly" };
    static readonly string[] OftenTip = { "", "Now and then: in 3 of 100 pictures, or fewer", "In up to 1 of 8 pictures", "In up to half of the pictures. In a group with many of these they take turns" };
    string rName = "", rGroup = "", rRating = "sfw", rFind = "", rKey = ""; bool rMan; RuleSet rules; RuleShares shown; RuleList ruleList;
    readonly Dictionary<string, Stack<string>> ruleUndo = new Dictionary<string, Stack<string>>(); Task ruleSaving = Task.CompletedTask; int shareTurn;
    readonly ContentControl ruleBoard = new ContentControl { Focusable = false }, ruleHead = new ContentControl { Focusable = false };

    bool extraNew;
    /// Opens the editor on a theme
    internal void OpenRules(string theme, string rating) { rName = theme; if (!string.IsNullOrEmpty(rating)) rRating = rating; rKey = ""; Go("rules"); }

    async Task<Action> RulesView()
    {
        ruleList = await Api.Get<RuleList>("/api/rules"); var rows = ruleList.themes; extraNew = (await Api.Get<ExtraInfo>("/api/packs/extra")).newer;
        if (!rows.Any(x => x.name == rName)) rName = rows.Any(x => x.name == mTheme) ? mTheme : rows.FirstOrDefault()?.name ?? "";
        var has = rows.FirstOrDefault(x => x.name == rName)?.ratings ?? new List<string>(); if (!has.Contains(rRating)) rRating = has.Contains(mRating) ? mRating : has.FirstOrDefault() ?? "";
        string key = $"{rName}|{rRating}|{rMan}";
        if (key != rKey && rName != "")
        {
            rules = null; shown = null; rFind = "";
            rules = await Api.Get<RuleSet>($"/api/rules/one?theme={Api.Enc(rName)}&rating={Api.Enc(rRating)}&man={(rMan ? 1 : 0)}"); if (rules.groups.All(g => g.key != rGroup) && !Written(rGroup)) rGroup = "outfits";
            rKey = key;
        }
        return () =>
        {
            FrameworkElement list = Col(8, Bar(B("New theme", () => NewRules(null), "plain", "Makes a theme of your own, starting from one that is here"), B("Make a copy", () => NewRules(rName), "", $"Makes a theme of your own that starts with everything of {rName}. You can change all of it"),
                        B("Remove theme", RemoveRules, "", Row_?.own == true ? $"Takes {rName} away. Its file goes to the folder data\\removed" : ruleList.publisher ? "This is the last theme, so it can't be removed" : "This theme came with the app or has characters, so it can't be removed", Row_?.own == true),
                        B("Export themes", ExportThemes, "plain", "Saves all themes, or the ones you tick, with their ratings in one JSON file, to edit it in another program"),
                        B("Import themes", ImportThemes, "plain", "Takes in JSON files with themes. You see what changes first")),
                    Bar(B(extraNew ? "Update R and 18+" : "Get R and 18+", GetExtra, extraNew ? "main" : "plain", extraNew ? "There are newer files for the ratings R and 18+. Your own copies stay. Adults only" : "Downloads the optional files that add the ratings R and 18+ to the themes. Adults only")),
                    Col(2, rows.Select(x =>
                    {
                        string n = x.name; var dot = T(x.@fixed || ruleList.publisher ? "" : x.own ? "yours" : "", "soft", 12); dot.VerticalAlignment = VerticalAlignment.Center; DockPanel.SetDock(dot, Dock.Right);
                        var b = B(new DockPanel { Children = { dot, T(n, n == rName ? "lemon" : "text", 14, n == rName) } }, () => { if (n == rName) return; rName = n; Render(); }, "plain", $"Shows {n}: {string.Join(", ", x.ratings.Select(r => Rated(r)))}" + (x.@fixed ? ". It came with the app and is read-only" : "")); b.HorizontalContentAlignment = HorizontalAlignment.Stretch; b.Margin = new Thickness(0); AutomationProperties.SetName(b, n); AutomationProperties.SetItemStatus(b, n == rName ? "on" : ""); return (object)b;
                    }).ToArray()));
            Put(Keep(Col(12, H2("Themes"), list), "rules"), 290, rules == null ? Soft("There are no themes yet. Import a file with themes.") : RulePage(), null, 0, true); if (shown == null && rules != null) Run(Shares);
        };
    }
    RuleRow Row_ => ruleList?.themes.FirstOrDefault(x => x.name == rName);
    static bool Written(string group) => group == "positive";

    public class ExtraInfo { public string page, host; public long size; public bool here, some, newer; }
    /// The optional prompt files for R and 18+: they are not part of the app, so they are only downloaded on a yes
    internal async Task GetExtra()
    {
        var x = await Api.Get<ExtraInfo>("/api/packs/extra"); bool go = false;
        new Dialog("Get R and 18+", d => Col(14,
            T("Adults only", "text", 15, true),
            T("These files add the ratings R and 18+ to the themes that came with the app. They contain sexually explicit text. Only go on if you are 18 or older and this is allowed where you live."),
            Soft($"They come from {x.host}, from the SpaceLemon Studio project ({Math.Max(1, x.size / 1024):N0} KB). Page: {x.page}"),
            x.some ? Note("You have prompt files for R or 18+ already. They are replaced; the old ones go to the folder data\\removed.") : null,
            Bar(B("I am 18 or older, download", () => { go = true; d.Close(); }, "main", "Downloads the files and adds the ratings"), B("Cancel", () => d.Close()))), 480).ShowDialog();
        if (!go) return;
        Toast("Downloading the prompts for R and 18+...");
        var r = await Api.Post<Packed>("/api/packs/extra", new { agreed = true });
        cuts.Clear(); rKey = ""; await LoadFolders(); Render();
        Toast("R and 18+ are here." + (r.left > 0 ? $" {Many(r.left, "line")} about the young were left out." : ""));
    }

    /// Asks which themes: all of them, or the ticked ones
    async Task ExportThemes()
    {
        var all = ruleList.themes.Select(x => x.name).ToList(); var on = new HashSet<string>(all); bool go = false; var list = new WrapPanel(); var ok = new ContentControl { Focusable = false };
        void foot() => ok.Content = Bar(B(on.Count == all.Count ? "Export all" : $"Export {on.Count}", () => { go = true; Window.GetWindow(ok)?.Close(); }, "main", "Choose where the file goes", on.Count > 0), B("Cancel", () => Window.GetWindow(ok)?.Close()));
        void fill() { list.Children.Clear(); foreach (var n in all) { var t = Tick(Rated(n), on.Contains(n), v => { if (v) on.Add(n); else on.Remove(n); foot(); }); t.Width = 156; t.Margin = new Thickness(0, 3, 0, 3); list.Children.Add(t); } foot(); }
        void only(IEnumerable<string> names) { on.Clear(); on.UnionWith(names); fill(); } fill(); var scroll = Scroll(list); scroll.MaxHeight = 420;
        new Dialog("Export themes", d => Col(14, T("Which themes go into the file? Each one with all its ratings."), Bar(B("All", () => only(all), "", "Ticks every theme"), B("None", () => only(new string[0]), "", "Takes all ticks away"), B("Only " + Rated(rName), () => only(new[] { rName }), "", "Only the theme that is open now")), scroll, ok), 600).ShowDialog();
        if (go) await SaveThemes(on.Count == all.Count ? null : all.Where(on.Contains).ToList());
    }
    async Task SaveThemes(List<string> only)
    {
        await ruleSaving; if (only == null) Toast("Collecting all themes...");
        var got = await Api.Get<ThemeFile>("/api/rules/file?" + string.Join("&", (only ?? new List<string>()).Select(n => "name=" + Api.Enc(n))));
        var o = new Microsoft.Win32.SaveFileDialog { Filter = "JSON file|*.json", Title = "Export themes", FileName = only?.Count == 1 ? only[0] + ".json" : $"themes {DateTime.Now:yyyy-MM-dd}.json", InitialDirectory = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments) }; if (o.ShowDialog(this) != true) return;
        try { System.IO.File.WriteAllText(o.FileName, got.text, new System.Text.UTF8Encoding(false)); } catch (Exception e) when (e is System.IO.IOException || e is UnauthorizedAccessException) { throw new Problem("The file could not be saved there: " + e.Message); }
        Toast($"{(only?.Count == 1 ? "The theme is" : "The themes are")} saved. Edit the file, then press Import themes.");
    }
    async Task ImportThemes()
    {
        await ruleSaving; var o = new Microsoft.Win32.OpenFileDialog { Filter = "JSON files|*.json", Title = "Choose files with themes", Multiselect = true }; if (o.ShowDialog(this) != true) return; var texts = new List<string>();
        try { foreach (var f in o.FileNames) texts.Add(System.IO.File.ReadAllText(f)); } catch (Exception e) when (e is System.IO.IOException || e is UnauthorizedAccessException) { throw new Problem("The file could not be opened: " + e.Message); }
        await TakeThemes(texts, o.FileNames.Select(System.IO.Path.GetFileName).ToList());
    }
    async Task TakeThemes(List<string> texts, List<string> names)
    {
        var rows = new List<ThemeChange>(); var left = new List<string>(); var twice = new List<string>(); var here = new HashSet<string>(); List<string> others = null; bool go = false, only = false;
        for (int i = 0; i < texts.Count; i++)
            try { var got = await Api.Post<ThemeFile>("/api/rules/file", new { text = texts[i] }); rows.AddRange(got.rows); left.AddRange(got.left); twice.AddRange(got.twice); here.UnionWith(got.names); others = others == null ? got.others : others.Intersect(got.others).ToList(); } catch (Problem e) when (texts.Count > 1) { throw new Problem($"{names[i]}: {e.Message}"); }
        if (rows.Count == 0 && left.Count == 0 && (others.Count == 0 || here.Count < 2)) { Toast("Nothing in this file is different from what is here."); return; }
        FrameworkElement words(string name, List<string> l) { if (l.Count == 0) return null; var t = Soft($"{name}: {string.Join(", ", l.Take(12))}{(l.Count > 12 ? $" and {l.Count - 12} more" : "")}"); t.ToolTip = l.Count > 12 ? string.Join(", ", l) : null; return t; }
        string sum(ThemeChange x) => string.Join(", ", new[] { x.added.Count > 0 ? $"{x.added.Count} added" : "", x.gone.Count > 0 ? $"{x.gone.Count} removed" : "", x.moved.Count > 0 ? $"{x.moved.Count} changed" : "", x.prompts.Count > 0 ? string.Join(" and ", x.prompts) + " prompt" : "", x.other ? "group settings" : "" }.Where(s => s != ""));
        FrameworkElement one(IGrouping<string, ThemeChange> g)
        {
            if (g.First().what == "new theme") return Col(2, T("New theme " + g.Key, "text", 14, true), Soft($"{string.Join(", ", g.Select(x => Rated(x.rating)).Distinct())}. {g.Sum(x => x.added.Count)} tags"));
            return Col(4, T(g.Key, "text", 14, true), Col(6, g.Select(x => (object)(x.what == "removed" ? T($"{Rated(x.rating)} goes: it is not in the file", "bad", 13)
                : Col(2, T($"{Rated(x.rating)}{(x.what == "new rating" ? " (new)" : "")}, {x.part}: {sum(x)}", "text", 13), x.what == "new rating" ? null : words("Added", x.added), words("Removed", x.gone), words("Another frequency or influence", x.moved)))).ToArray()));
        }
        var list = Scroll(Col(12, rows.GroupBy(x => x.name).Select(g => (object)one(g)).ToArray())); list.MaxHeight = 420;
        bool some = rows.Count > 0 || others.Count > 0 && left.Count == 0; var goes = Soft("These go: " + string.Join(", ", others)); goes.Visibility = Visibility.Collapsed;
        new Dialog("Import themes", d => Col(14, rows.Count == 0 ? T(left.Count == 0 ? "The themes in this file are the same as the ones that are here." : "Nothing in this file can be changed here.") : T("This is what changes. A theme from the file overwrites the one with the same name. The old one goes to the folder data\\removed."), rows.Count == 0 ? null : list, twice.Count == 0 ? null : Note($"Listed under two frequencies, so the higher one counts: {string.Join(", ", twice.Distinct().Take(12))}{(twice.Distinct().Count() > 12 ? $" and {twice.Distinct().Count() - 12} more" : "")}"),
            others.Count == 0 ? null : Col(4, Tick(others.Count == 1 ? "Remove the other theme, which is not in the file" : $"Remove the {others.Count} other themes, which are not in the file", false, v => { only = v; goes.Visibility = v ? Visibility.Visible : Visibility.Collapsed; }, "Then you have only the themes from the file. The others go to the folder data\\removed"), goes), left.Count == 0 ? null : Note("Left out: " + string.Join(" ", left.Distinct())),
            Bar(!some ? null : B("Import", () => { go = true; d.Close(); }, "main", "Changes the themes as shown here"), B(!some ? "Close" : "Cancel", () => d.Close()))), 560).ShowDialog();
        if (!go) return;
        for (int i = 0; i < texts.Count; i++) await Api.Post<ThemeFile>("/api/rules/file", new { text = texts[i], go = true, remove = only && i == texts.Count - 1 ? others : new List<string>() });
        ruleUndo.Clear(); rKey = ""; if (rows.Count > 0) rName = rows[0].name; else if (only) rName = here.OrderBy(x => x, StringComparer.Ordinal).First(); Forget(); await LoadFolders(); Render(); Toast("The themes are imported.");
    }
    /// What Create worked out with the words of before
    void Forget() { foreach (var k in forms.Keys.Where(k => k.StartsWith("make:")).ToList()) forms.Remove(k); cuts.Clear(); }

    // ------------------------------------------------------------ a theme in one of its ratings
    DockPanel rulePage; // this stays, only what is in it changes
    FrameworkElement RulePage() { DrawRuleHead(); DrawBoard(); if (rulePage == null) { DockPanel.SetDock(ruleHead, Dock.Top); rulePage = new DockPanel { Margin = new Thickness(16, 14, 16, 14), Children = { ruleHead, ruleBoard } }; } return rulePage; }
    RuleGroup Group => rules?.groups.FirstOrDefault(g => g.key == rGroup);
    Stack<string> Undone { get { if (!ruleUndo.TryGetValue(rKey, out var s)) ruleUndo[rKey] = s = new Stack<string>(); return s; } }
    /// What came with the app can be looked at, not changed: a new version overwrites it
    bool Locked => rules?.@fixed == true;
    void DrawRuleHead()
    {
        var sex = Tabs(rMan ? "man" : "woman", v => { if (rMan == (v == "man")) return; rMan = v == "man"; Render(); }, ("woman", "Women", "The prompts and tags for women"), ("man", "Men", "The prompts and tags for men")); sex.Width = 190;
        var tools = Locked ? Bar(sex, B("Make a copy", () => NewRules(rName), "main", "Makes a theme of your own from this one, and opens it so you can change it"), HelpButton("rules")) : Bar(sex, B("Undo", UndoRules, "", "Takes back your last change of the tags", Undone.Count > 0), HelpButton("rules")); DockPanel.SetDock(tools, Dock.Right);
        var has = Row_?.ratings ?? new List<string>(); var rates = Tabs(rRating, v => { if (v == rRating) return; rRating = v; Render(); }, has.Select(r => (r, Rated(r), $"What {rName} is like in {Rated(r)}")).ToArray()); rates.HorizontalAlignment = HorizontalAlignment.Left; rates.MinWidth = 76 * has.Count; AutomationProperties.SetName(rates, "Ratings of this theme");
        var title = Col(6, H2(rName), Bar(rates, B("Add rating", AddRating, "plain", "Gives this theme another rating, that starts as a copy of one that is here", !Locked), B("Remove rating", DropRating, "plain", has.Count < 2 ? "A theme needs at least one rating" : $"Takes {Rated(rRating)} out of this theme. It can't be chosen for it any more", !Locked && has.Count > 1)),
            Soft(Locked ? "This theme came with the app and is read-only. Make a copy to change it." : "Changes are saved at once."));
        var groups = new WrapPanel { Margin = new Thickness(0, 8, 0, 4) };
        foreach (var (k, n, tip, count) in new[] { ("positive", "Positive prompt", "What every picture of this theme and rating gets", -1) }.Concat(rules.groups.Select(g => (g.key, g.name, g.tip, g.terms.Count))))
        {
            bool on = k == rGroup && rFind == ""; var text = new StackPanel { Orientation = Orientation.Horizontal, Children = { T(n, on ? "dark" : "text", 13) } }; if (count >= 0) { var c = T(count.ToString(), on ? "dark" : "soft", 11); c.Margin = new Thickness(6, 2, 0, 0); c.MinWidth = 13; text.Children.Add(c); }
            var b = B(text, () => { rGroup = k; rFind = ""; DrawRuleHead(); DrawBoard(); }, "", tip); b.Padding = new Thickness(10, 5, 10, 5); b.Margin = new Thickness(0, 0, 5, 5); if (on) b.Background = Brush("lemon"); AutomationProperties.SetName(b, n); AutomationProperties.SetItemStatus(b, on ? "on" : ""); groups.Children.Add(b);
        }
        ruleHead.Content = Col(0, new DockPanel { Children = { tools, title } }, groups);
    }
    void DrawBoard()
    {
        if (Written(rGroup) && rFind == "") { ruleBoard.Content = WordsPage(); return; }
        var g = Group; var board = new ContentControl { Focusable = false };
        var find = Box(rFind, v => { rFind = v.Trim(); board.Content = Columns(); }, "Find in all groups"); find.Width = 170; AutomationProperties.SetName(find, "Find a word"); find.LostKeyboardFocus += (s, e) => DrawRuleHead();
        var off = Tick("Don't use this group", !g.on, v => { if (g.on == v) Change(() => g.on = !v, true); }, "Leaves the whole group out. The words stay here, for when you want them back"); off.VerticalAlignment = VerticalAlignment.Center; if (Locked) off.Visibility = Visibility.Collapsed;
        board.Content = Columns();
        var how = Soft(Locked ? "The column says how often a tag is used. The number next to a tag is its influence." : "The column says how often a tag is used. Click a tag for more influence, right-click for less. To add one, type it at the top of a column and press Enter." + (OneOnly.Contains(g.key) ? " A picture has one of these at a time, so many tags together take turns." : ""));
        var top = Col(8, Soft(g.tip), how, Bar(find, off));
        top.Margin = new Thickness(0, 0, 0, 8); DockPanel.SetDock(top, Dock.Top); board.Opacity = g.on || rFind != "" ? 1 : .4; ruleBoard.Content = new DockPanel { Children = { top, board } };
    }
    static readonly string[] OneOnly = { "roles", "outfits", "tops", "bottoms", "shoes", "actions", "poses", "arms", "views", "faces" };
    static bool Alike(string a, string b) => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
    readonly StackPanel[] ruleChips = new StackPanel[4]; readonly TextBlock[] ruleCounts = new TextBlock[4]; readonly ScrollViewer[] ruleScroll = new ScrollViewer[4]; readonly TextBox[] ruleFind = new TextBox[4]; string ruleOn = "";
    List<(RuleGroup g, RuleTerm t)> WordsAt(int level) => (rFind == "" ? new[] { Group } : rules.groups.ToArray()).SelectMany(g => g.terms.Where(t => t.level == level && t.text.IndexOf(rFind, StringComparison.OrdinalIgnoreCase) >= 0).Select(t => (g, t))).OrderBy(x => x.t.text, StringComparer.CurrentCultureIgnoreCase).ToList();
    /// New tags in the columns that are there: they stay scrolled to where they are
    void FillColumns()
    {
        if (ruleChips.Skip(1).Any(x => x == null)) return; // the columns are still being made
        for (int i = 1; i < 4; i++) { var words = WordsAt(i); int all = words.Count; string find = ruleFind[i]?.Text.Trim() ?? ""; if (find != "") words.RemoveAll(x => x.t.text.IndexOf(find, StringComparison.OrdinalIgnoreCase) < 0); ruleCounts[i].Text = find == "" ? all.ToString() : $"{words.Count} of {all}"; ruleChips[i].Children.Clear(); foreach (var (g, t) in words) ruleChips[i].Children.Add(Chip(g, t)); }
    }
    /// At the top of a column: what is typed there goes into that column
    TextBox AddBox(int level)
    {
        var add = Box("", v => { }, "Add a tag"); add.Margin = new Thickness(6, 0, 6, 5); add.Padding = new Thickness(7, 3, 6, 3); add.FontSize = 14; add.Background = Brushes.Transparent; add.ToolTip = "Type a tag and press Enter. Several at once: put commas between them"; AutomationProperties.SetName(add, "New words " + Often[level]); TagHelp.Attach(add);
        void put()
        {
            var words = add.Text.Split(',', '\n').Select(x => x.Trim()).Where(x => x != "").Distinct(StringComparer.OrdinalIgnoreCase).ToList(); if (words.Count == 0) return; add.Text = ""; var g = Group;
            Change(() => { foreach (var w in words) { string bare = Bare(w); g.terms.RemoveAll(t => Alike(t.text, bare)); g.terms.Add(new RuleTerm { text = bare, level = level, force = Force(w) }); } }); add.Focus();
            if (ruleFind[level]?.Text != "") ruleFind[level].Text = ""; ruleChips[level].UpdateLayout(); string first = words.Select(Bare).OrderBy(x => x, StringComparer.CurrentCultureIgnoreCase).First(); ruleChips[level].Children.OfType<FrameworkElement>().FirstOrDefault(x => Alike(AutomationProperties.GetName(x), "Word " + first))?.BringIntoView(); // it is somewhere in the alphabet: show where
        }
        add.KeyDown += (s, e) => { if (e.Key == Key.Enter && !TagHelp.Open) { e.Handled = true; Run(put); } };
        return add;
    }
    /// Only the tags of this column that have these letters
    TextBox FindBox(int level)
    {
        var find = Box("", v => FillColumns(), "Search"); find.Margin = new Thickness(6, 0, 6, 8); find.Padding = new Thickness(7, 3, 6, 3); find.FontSize = 14; find.Background = Brushes.Transparent; find.ToolTip = "Shows only the tags of this column with these letters. Esc clears it"; AutomationProperties.SetName(find, "Search " + Often[level]);
        find.KeyDown += (s, e) => { if (e.Key == Key.Escape) { e.Handled = true; find.Text = ""; } }; return find;
    }
    /// Three columns, from regularly to rarely. A word is dragged to another one, or moved with a click
    FrameworkElement Columns()
    {
        var all = new Grid(); int col = 0; string on = $"{rKey}|{rGroup}|{rFind}", was_ = ruleOn; var had = ruleFind.Select(x => x?.Text ?? "").ToArray(); Array.Clear(ruleFind, 0, 4); Array.Clear(ruleChips, 0, 4); var was = ruleScroll.Select(x => on == ruleOn && x != null ? x.VerticalOffset : 0).ToArray(); ruleOn = on; bool type = rFind == "";
        foreach (int i in new[] { 3, 2, 1 })
        {
            int at = i; var chips = ruleChips[i] = new StackPanel { Margin = new Thickness(6, 2, 2, 8) }; var find = ruleFind[i] = type ? FindBox(i) : null; if (find != null && on == was_) find.Text = had[i];
            var name = T(Often[i], "text", 13, true); var count = ruleCounts[i] = T("", "soft", 12); var scroll = ruleScroll[i] = new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, Content = chips }; DockPanel.SetDock(count, Dock.Right); var head = new DockPanel { Margin = new Thickness(10, 8, 10, 4), Children = { count, name }, ToolTip = OftenTip[i], Background = Brushes.Transparent }; DockPanel.SetDock(head, Dock.Top);
            var box = new Border { Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(8), Margin = new Thickness(col == 0 ? 0 : 4, 0, col == 2 ? 0 : 4, 0), AllowDrop = !Locked, Child = new DockPanel { Children = { head, scroll } } };
            if (type) { DockPanel.SetDock(find, Dock.Top); ((DockPanel)box.Child).Children.Insert(1, find); if (!Locked) { var add = AddBox(i); DockPanel.SetDock(add, Dock.Top); ((DockPanel)box.Child).Children.Insert(1, add); } }
            AutomationProperties.SetName(box, "Column " + Often[i]);
            box.DragEnter += (s, e) => box.BorderBrush = Brush("lemon"); box.DragLeave += (s, e) => box.BorderBrush = Brush("line");
            box.Drop += (s, e) => { box.BorderBrush = Brush("line"); if (e.Data.GetData(typeof(RuleTerm)) is RuleTerm t) { e.Handled = true; Dispatcher.BeginInvoke(new Action(() => Run(() => MoveWord(t, at)))); } };
            if (was[i] > 0) scroll.ScrollToVerticalOffset(was[i]);
            all.ColumnDefinitions.Add(new ColumnDefinition()); Grid.SetColumn(box, col++); all.Children.Add(box);
        }
        FillColumns(); return all;
    }
    /// The small number of a tag, and why it is what it is
    static void Often100(TextBlock t, int n)
    {
        t.Text = n < 0 ? "0%" : n == 0 ? "<1%" : n + "%"; t.Foreground = Brush(n < 0 ? "lemon" : "soft");
        t.ToolTip = n == -1 ? "Never used: the negative prompt has this tag. Take it out there, in Advanced, or remove it here" : n == -2 ? "Not used: this is a place or a part of one, and characters are drawn on a white page" : n == 100 ? "In every picture: the positive prompt has this tag" : null;
    }
    Button Chip(RuleGroup g, RuleTerm t)
    {
        int n = 0; bool known = shown?.shares != null && shown.shares.TryGetValue(t.text, out n); var share = T("", "soft", 11); if (known) Often100(share, n); share.VerticalAlignment = VerticalAlignment.Center; share.Margin = new Thickness(6, 0, 0, 0); share.Tag = t; DockPanel.SetDock(share, Dock.Right);
        var more = new Button { Content = T("\u22ef", "soft", 15), Style = (Style)Application.Current.Resources["plain"], Padding = new Thickness(5, 0, 5, 2), Margin = new Thickness(4, 0, -4, 0), ToolTip = "Move this tag to another column, or remove it" }; AutomationProperties.SetName(more, "More for " + t.text); DockPanel.SetDock(more, Dock.Right);
        var much = T(t.force.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture), t.force == 1 ? "soft" : "lemon", 11); much.Width = 18; much.TextAlignment = TextAlignment.Center; if (t.force == 1) much.Opacity = .55; share.Width = 27; share.TextAlignment = TextAlignment.Right; much.VerticalAlignment = VerticalAlignment.Center; much.Margin = new Thickness(6, 0, 0, 0); DockPanel.SetDock(much, Dock.Right);
        var text = T(t.text, t.force < 1 ? "soft" : "text", 14); var b = new Button { Style = (Style)Application.Current.Resources["card"], Content = new DockPanel { Children = { more, share, much, text } }, Padding = new Thickness(8, 3, 6, 3), Margin = new Thickness(0, 0, 4, 4), HorizontalContentAlignment = HorizontalAlignment.Stretch, Background = Brush("raise"), ToolTip = (rFind == "" ? "" : g.name + ". ") + "Click for more influence, right-click for less. 1.0 is normal. Drag it to another column to change how often it is used. The number with %: in how many of 100 pictures it comes up" }; AutomationProperties.SetName(b, "Word " + t.text);
        if (Locked) { more.Visibility = Visibility.Collapsed; b.ToolTip = (rFind == "" ? "" : g.name + ". ") + "This came with the app and is read-only. Make a copy to change it. The number with %: in how many of 100 pictures it comes up"; return b; }
        Point? from = null; b.PreviewMouseLeftButtonDown += (s, e) => from = e.GetPosition(null); b.PreviewMouseLeftButtonUp += (s, e) => from = null;
        b.PreviewMouseMove += (s, e) => { if (from is Point p && e.LeftButton == MouseButtonState.Pressed && (e.GetPosition(null) - p).Length > 6) { from = null; b.ReleaseMouseCapture(); b.Opacity = .5; DragDrop.DoDragDrop(b, new DataObject(typeof(RuleTerm), t), DragDropEffects.Move); b.Opacity = 1; } };
        b.KeyDown += (s, e) => { int to = e.Key == Key.Left ? t.level + 1 : e.Key == Key.Right ? t.level - 1 : -1; if (e.Key == Key.Delete) { e.Handled = true; Run(() => DropWord(g, t)); } else if (to >= 1 && to <= 3) { e.Handled = true; Run(() => MoveWord(t, to)); } };
        void force(int by) { double v = Math.Round(Math.Max(.5, Math.Min(1.5, t.force + by * .1)), 1); if (v != t.force) Change(() => t.force = v); }
        b.Click += (s, e) => Run(() => force(1)); b.MouseRightButtonUp += (s, e) => { e.Handled = true; Run(() => force(-1)); };
        more.Click += (s, e) => { e.Handled = true; menu(); };
        void menu()
        {
            var pop = new Popup { PlacementTarget = b, Placement = PlacementMode.Bottom, StaysOpen = false, AllowsTransparency = true }; var col = new StackPanel { Width = 190 };
            void item(string label, string tip, bool on, Action go) { var x = B(T(label, on ? "lemon" : "text", 13, on), () => { pop.IsOpen = false; go(); }, "plain", tip); x.HorizontalContentAlignment = HorizontalAlignment.Left; x.Margin = new Thickness(0); AutomationProperties.SetName(x, label); col.Children.Add(x); }
            for (int i = 3; i >= 1; i--) { int at = i; item(Often[i], OftenTip[i], t.level == i, () => MoveWord(t, at)); }
            col.Children.Add(new Border { Height = 1, Background = Brush("line"), Margin = new Thickness(6, 4, 6, 4) }); item("Remove tag", "Takes the tag out of this group", false, () => DropWord(g, t));
            pop.Child = new Border { Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(8), Padding = new Thickness(4), Child = col }; pop.IsOpen = true;
        }
        return b;
    }
    void MoveWord(RuleTerm t, int level) { if (t.level != level) Change(() => t.level = level); }
    void DropWord(RuleGroup g, RuleTerm t) => Change(() => g.terms.Remove(t));
    /// Every change is saved at once. Undo has the groups as they were
    void Change(Action what, bool whole = false)
    {
        Undone.Push(Api.Js.Serialize(rules.groups)); what(); Store(whole);
    }
    void Store(bool whole)
    {
        DrawRuleHead(); if (whole) DrawBoard(); else FillColumns(); string theme = rName, rating = rRating, key = rKey; bool man = rMan;
        var send = rules.groups.ToDictionary(g => g.key, g => (object)new { g.on, g.rare, terms = g.terms.GroupBy(t => t.text).ToDictionary(t => t.Key, t => t.First().level), force = g.terms.Where(t => t.force != 1).GroupBy(t => t.text).ToDictionary(t => t.Key, t => t.First().force) }); var last = ruleSaving;
        ruleSaving = after(); Run(() => ruleSaving);
        async Task after()
        {
            try { await last; } catch (Exception) { }
            try { await Api.Do("/api/rules/save", new { theme, rating, man, groups = send }); }
            catch (Problem) { if (rKey == key && Undone.Count > 0) { rules.groups = Api.Js.Deserialize<List<RuleGroup>>(Undone.Pop()); DrawRuleHead(); DrawBoard(); } throw; }
            Forget(); if (rKey == key) await Shares();
        }
    }
    void UndoRules() { if (Undone.Count == 0) return; rules.groups = Api.Js.Deserialize<List<RuleGroup>>(Undone.Pop()); Store(true); }
    void NewRules(string like)
    {
        string name = like == null ? "" : "my " + like.Replace('_', ' '), from = like ?? rName; var all = ruleList.themes.Select(x => x.name).ToList();
        new Dialog(like == null ? "New theme" : $"A copy of {like}", d => Col(14, Field("Name", Box(name, v => name = v, "For example: cherry blossom", 40)), Field("Start with", Pick(Same(all), from, v => from = v, "Start with")),
            Soft("You get a copy of this theme with all its ratings, and can change all of it."),
            Bar(B("Create theme", async () => { var r = await Api.Post<Named>("/api/rules/new", new { theme = from, name }); await LoadFolders(); d.Close(); rName = r.name; rKey = ""; Render(); Toast($"The theme {r.name} is ready. You can use it in Create right away."); }, "main", "Makes the theme and opens it here"), B("Cancel", () => d.Close())))).ShowDialog();
    }
    async Task RemoveRules()
    {
        if (!Dialog.Sure($"Remove the theme {rName}? Its file moves to the folder data\\removed. Pictures you made with it stay in Characters.", "Remove")) return;
        await ruleSaving; await Api.Do("/api/rules/remove", new { theme = rName }); await LoadFolders(); rName = ""; rKey = ""; Render(); Toast("Removed.");
    }
    void AddRating()
    {
        var has = Row_.ratings; var every = ruleList.themes.SelectMany(x => x.ratings).Distinct().Where(r => !has.Contains(r)).ToList(); string name = every.Count > 0 ? every[0] : "+", own = "", theme = rName, like = rRating; var from = new ContentControl { Focusable = false };
        void draw() { var there = ruleList.themes.First(x => x.name == theme).ratings; if (!there.Contains(like)) like = there.Contains(name) ? name : there.Last(); from.Content = Pick(Same(there), like, v => like = v, "Rating to start with"); }
        draw(); var box = Field("Name", Box("", v => own = v, "For example: cosy", 40)); box.Visibility = name == "+" ? Visibility.Visible : Visibility.Collapsed;
        new Dialog($"Another rating for {rName}", d => Col(14, Field("Rating", Pick(Same(every).Concat(new[] { ("+", "A new one...") }), name, v => { name = v; box.Visibility = v == "+" ? Visibility.Visible : Visibility.Collapsed; }, "Rating")), box,
            Row(Field("Start as a copy of", Pick(Same(ruleList.themes.Select(x => x.name)), theme, v => { theme = v; draw(); }, "Theme to start with")), Field("in", from)), Soft("You get its prompts and tags, and can change all of it."),
            Bar(B("Add rating", async () => { await ruleSaving; var r = await Api.Post<Named>("/api/rules/rating", new { theme = rName, name = name == "+" ? own : name, like_theme = theme, like }); await LoadFolders(); d.Close(); rRating = r.name; rKey = ""; Render(); Toast($"{rName} has the rating {Rated(r.name)} now."); }, "main", "Adds the rating and opens it"), B("Cancel", () => d.Close())))).ShowDialog();
    }
    async Task DropRating()
    {
        if (!Dialog.Sure($"Take {Rated(rRating)} out of the theme {rName}? A copy of the theme as it is now goes to the folder data\\removed. Your pictures stay.", "Remove")) return;
        await ruleSaving; await Api.Do("/api/rules/unrate", new { theme = rName, rating = rRating }); await LoadFolders(); rKey = ""; Render(); Toast("Removed.");
    }
    /// The positive prompt
    FrameworkElement WordsPage()
    {
        string text = rules.positive, name = "Positive prompt";
        var about = Soft("Every picture of this theme and rating gets this. {prompt} marks the place of the character, the clothes and the pose. What must not be in a picture is the same for all themes: see Negative prompt in Advanced.");
        if (Locked) { var fixed_ = new TextBox { Text = text, IsReadOnly = true, TextWrapping = TextWrapping.Wrap, MinLines = 4 }; AutomationProperties.SetName(fixed_, name); var look = Col(12, Field(name, fixed_), about); look.MaxWidth = 900; look.HorizontalAlignment = HorizontalAlignment.Left; return look; }
        var area = TagArea(text, 7, v => text = v); AutomationProperties.SetName(area, name);
        var page = Col(12, Field(name, area), about,
            Bar(B($"Save {name.ToLower()}", async () => { await ruleSaving; await Api.Do("/api/rules/save", new { theme = rName, rating = rRating, man = rMan, positive = text }); Forget(); rKey = ""; Render(); Toast($"Saved for {(rMan ? "men" : "women")}. New pictures use it."); }, "main", $"New pictures of {(rMan ? "men" : "women")} in {rName} with {Rated(rRating)} use it")));
        page.MaxWidth = 900; page.HorizontalAlignment = HorizontalAlignment.Left; return new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, Content = page };
    }

    // ------------------------------------------------------------ the small numbers: in how many of 100 pictures a word is
    async Task Shares()
    {
        if (rName == "" || rRating == "") return; int mine = ++shareTurn; var got = await Api.Get<RuleShares>($"/api/rules/shares?theme={Api.Enc(rName)}&rating={Api.Enc(rRating)}&man={(rMan ? 1 : 0)}");
        if (mine != shareTurn || View != "rules") return; shown = got;
        foreach (var x in Under(ruleBoard).OfType<TextBlock>().Where(x => x.Tag is RuleTerm)) { var t = (RuleTerm)x.Tag; if (got.shares.TryGetValue(t.text, out int n)) Often100(x, n); else x.Text = ""; }
    }
}
