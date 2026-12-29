// The Cards screen: a deck of playing cards, trading cards and a calendar, put together from the saved characters.
using System; using System.Collections.Generic; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Media; using static U;

public class PrintCard { public int i; public string f, name, title, rare, key; public bool costume, dressed, gone; }
public class PrintSet { public string lie, kind, rating, theme, name, paper, back, edge, scene; public List<string> themes; public bool every, costume, wide; public int year, per; public List<int[]> own; public List<PrintCard> cards; }
public class PrintMade { public string folder; public double at; public bool same, changed; public PrintSaved got; }
public class PrintSaved { public string folder, paper; public int cards, pages, spare; public List<ExportFile> files, backs; public List<CutPlace> places; }
public class CutPlace { public string name, lie, lined; public int cols, rows, n, first, last; public List<int[]> own; public double w, h; }
public class LinedUp { public string folder, file, front, backs, test, example, lined; public int sheet, cards; public double w, h; }

partial class Studio
{
    Dictionary<string, PrintSet> prints = new Dictionary<string, PrintSet>(); string pAt, pPlace = ""; bool pRandom; readonly HashSet<string> pNot = new HashSet<string>(); string pKind = "deck", pRating, pTheme = "", pCount = "9", pYear = "", pName = "", lastCostumes = ""; string[] pSuits = { "", "", "", "" }; bool pApart; // each suit has a theme of its own
    bool pChance = true, pEvery, pCostume = true, pWide; readonly HashSet<string> pOn = new HashSet<string>(); readonly ContentControl printBox = new ContentControl { Focusable = false };
    static readonly (string, string)[] Backs = { ("#8c1d2f", "Dark red"), ("#26315c", "Navy"), ("#1f5a46", "Green"), ("#5a2f78", "Purple"), ("#2b2b33", "Black"), ("#b8892b", "Gold"), ("#b84a78", "Pink"), ("#2f7f9a", "Teal") };
    static string PrintUrl(PrintSet p, PrintCard c, int wide) => $"/img/print/{p.kind}/{c.i}?w={wide}&v={c.key}";
    /// What stands behind the costumes, for the server
    string CardScene() => string.IsNullOrEmpty(pAt) ? "" : PlaceText(pAt, pPlace);
    async Task LoadPrints() => prints = await Api.Get<Dictionary<string, PrintSet>>("/api/prints") ?? new Dictionary<string, PrintSet>();

    async Task<Action> PrintsView()
    {
        await LoadPrints(); if (pAt == null) { string was = prints.TryGetValue("deck", out var d_) ? d_?.scene ?? "" : ""; pAt = was == "" || was == "auto" ? was : Scenes.FirstOrDefault(x => x.prompt == was)?.name ?? "own"; if (pAt == "own") pPlace = was; } // as it was the last time
        if (pRating == null) pRating = Ratings.FirstOrDefault() ?? "sfw"; if (pYear == "") pYear = (DateTime.Today.Year + (DateTime.Today.Month > 6 ? 1 : 0)).ToString();
        return () =>
        {
            const string any = "random"; var have = Ratings.Where(r => Lib.Any(x => x.rating == r)).ToList(); // a rating without pictures has nothing for a card
            var dice = have.Where(r => !pNot.Contains(r)).ToList(); if (dice.Count == 0) dice = have; if (have.Count < 2) pRandom = false; var from = new HashSet<string>(pRandom ? dice : new List<string> { pRating });
            var pickFrom = new WrapPanel(); foreach (var n in have) { var r = n; var t = Tick(Rated(r), dice.Contains(r), on => { if (on) pNot.Remove(r); else if (dice.Count > 1) pNot.Add(r); else Toast("At least one rating is needed."); Render(); }); AutomationProperties.SetName(t, "Card rating " + r); t.Margin = new Thickness(0, 3, 16, 3); pickFrom.Children.Add(t); }
            var themes = new[] { ("", "All themes") }.Concat(Same(Lib.Where(x => from.Contains(x.rating)).Select(x => x.theme).Distinct().OrderBy(x => x))).ToArray(); if (themes.All(x => x.Item1 != pTheme)) pTheme = "";
            var names = Lib.Where(x => from.Contains(x.rating) && (pTheme == "" || pKind == "deck" || x.theme == pTheme)).Select(x => x.name).Distinct().OrderBy(x => x, StringComparer.CurrentCultureIgnoreCase).ToList(); pOn.IntersectWith(names);
            var count = Soft(""); Button go = null;
            void total()
            {
                int n = pChance ? names.Count : pOn.Count; go.IsEnabled = n > 0;
                count.Text = names.Count == 0 ? "No characters with this rating." : n == 0 ? "Choose at least one character." : pKind == "deck" ? (pCostume ? "Made from your saved pictures, so it is ready at once. Nothing is drawn yet: look at who is on the cards first, and then draw the 14 costumes." : "Made from your saved pictures, so it is ready at once.") : pKind == "trade" ? "Made from your saved pictures. The numbers and the bio belong to the character." : pTheme == "" ? "Every month gets a character from a theme that fits it, if you have one." : "Twelve months, with characters from this theme.";
            }
            go = B("Make", async () =>
            {
                string kind = pKind; var old = prints.TryGetValue(kind, out var o) ? o : null; if (old != null && !Dialog.Sure(pKind == "deck" ? "Make a new deck? The one you see goes. A deck you saved stays in its folder." : pKind == "trade" ? "Make new trading cards? The ones you see go. What you saved stays in its folder." : "Make a new calendar? The one you see goes. What you saved stays in its folder.", "Make")) return;
                prints[kind] = await Api.Post<PrintSet>("/api/prints/" + kind, new { rating = pRandom ? any : pRating, ratings = pRandom ? dice : null, theme = pKind == "deck" ? "" : pTheme, themes = pApart ? pSuits : Enumerable.Repeat(pSuits[0], 4).ToArray(), names = pChance ? null : pOn.ToList(), every = pEvery, costume = pCostume, scene = pKind == "deck" && pCostume ? CardScene() : "", count = pCount, year = pYear, wide = pWide, name = pName, paper = old?.paper ?? "A4", per = old?.per ?? 0, lie = old?.lie ?? "side", back = old?.back }); await Poll(); DrawPrints();
            }, "main", "Puts it together from your saved pictures. You can change every card after that");
            var who = new WrapPanel(); if (!pChance) foreach (var n in names) { var t = HeadTick(Face(n), n, pOn.Contains(n), on => { if (on) pOn.Add(n); else pOn.Remove(n); total(); }); t.Width = 158; t.Margin = new Thickness(0, 3, 4, 3); who.Children.Add(t); }
            FrameworkElement suit(int i, string name) => Field(name, Pick(themes, themes.Any(x => x.Item1 == pSuits[i]) ? pSuits[i] : pSuits[i] = "", v => pSuits[i] = v, "Theme of " + name), "Every card of this suit has a character from this theme. When there are not enough, they come back in other pictures");
            for (int i = 0; i < 4; i++) if (themes.All(x => x.Item1 != pSuits[i])) pSuits[i] = "";
            FrameworkElement room()
            {
                var themed = (pApart ? pSuits : pSuits.Take(1)).Where(x => x != "").Distinct().ToList(); var fit = (themed.Count == 0 ? Scenes : Scenes.Where(x => x.themes.Intersect(themed).Any())).Where(x => x.name != "").GroupBy(x => x.name).Select(g => g.First()).ToList(); if (pAt != "" && pAt != "auto" && pAt != "own" && !fit.Any(x => x.name == pAt)) pAt = "auto";
                return Col(10, Field("Background of the costumes", Pick(new[] { ("", "None, a soft colour"), ("auto", "Fits the theme") }.Concat(fit.Select(x => (x.name, x.name))).Concat(new[] { ("own", "Write my own") }), pAt, v => { pAt = v; Render(); }, "Background of the costumes"), "What is behind the characters on the court cards and jokers. Fits the theme: every card gets a place from the theme of its character. It counts for the costumes you draw from now on. For one that is there already, click the card and press Draw again"),
                    pAt != "own" ? null : Field("Background in words", TagArea(pPlace, 2, v => pPlace = v, "For example: throne room, candles, red curtains"), "Short words separated by commas. {throne room|castle garden} picks one at random"));
            }
            FrameworkElement own = pKind == "deck" ? (FrameworkElement)Col(12, Tick("Draw court cards in costume", pCostume, v => { pCostume = v; Render(); }, "Your characters dressed as jacks, queens, kings and jokers. Kings are men and queens are women: when you have nobody left for one, the app makes somebody up. Off: your pictures as they are"), pCostume ? room() : null,
                    Tick("A character on every card", pEvery, v => pEvery = v, "Off: characters on the jacks, queens, kings and jokers, and the signs of the suit on the other cards"), Tick("Another theme for each suit", pApart, v => { pApart = v; if (v) for (int i = 1; i < 4; i++) pSuits[i] = pSuits[0]; Render(); }, "Off: one theme for the whole deck"),
                    pApart ? Col(12, Row(suit(0, "Spades"), suit(1, "Hearts")), Row(suit(2, "Clubs"), suit(3, "Diamonds"))) : suit(0, "Theme"))
                : pKind == "trade" ? Row(Field("How many cards", Box(pCount, v => pCount = v), "From 1 to 60. Nine fit on a page"), Field("Name of the set", Box(pName, v => pName = v, "For example: First series", 60), "Stands small at the bottom of every card"))
                : Row(Field("Year", Box(pYear, v => pYear = v, "", 4)), Field("Page", Pick(new[] { ("", "Upright"), ("wide", "Wide") }, pWide ? "wide" : "", v => pWide = v == "wide", "Page")));
            Put(Keep(Col(12, Join(H2("Cards and calendars"), HelpButton("prints")), Tabs(pKind, v => { pKind = v; Render(); }, ("deck", "Playing cards", "A full deck: 52 cards, two jokers and a back"), ("trade", "Trading cards", "One card for each character, with a rarity, numbers and the bio"), ("year", "Calendar", "Twelve months, with a character for each")),
                H3("1. Choose who"), Row(Field("Rating", Pick(Same(Ratings).Concat(have.Count > 1 ? new[] { (any, "Random") } : new (string, string)[0]), pRandom ? any : pRating, v => { pRandom = v == any; if (!pRandom) pRating = v; Render(); }, "Rating"), "Which of your saved pictures are used. Random mixes the ratings: every card gets one of its own"), pKind == "deck" ? null : Field("Theme", Pick(themes, pTheme, v => { pTheme = v; Render(); }, "Theme"))),
                pRandom ? Field("Pick from", pickFrom, "Every card gets a picture with one of these ratings, and a costume that fits it. They take turns. Only ratings that you have pictures with are shown") : null,
                Tabs(pChance ? "chance" : "tick", v => { pChance = v == "chance"; Render(); }, ("chance", "At random", "Everybody gets a turn before anybody comes back"), ("tick", "Choose characters", "Only the characters you tick")),
                pChance ? null : Col(8, Bar(B("All", () => { pOn.UnionWith(names); Render(); }), B("None", () => { pOn.Clear(); Render(); })), new Border { Background = Brush("raise"), CornerRadius = new CornerRadius(8), Child = new ScrollViewer { MaxHeight = 260, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Padding = new Thickness(10, 6, 4, 6), Content = who } }),
                H3("2. Choose what it is like"), own, count, go), "prints"), 380, printBox, null, 0, true);
            total(); DrawPrints();
        };
    }
    /// Nothing is drawn by a change: that is up to the person
    async Task ChangePrint(object what) { string kind = pKind; prints[kind] = await Api.Post<PrintSet>($"/api/prints/{kind}/change", what); await Poll(); DrawPrints(); }
    /// Something about the pages or the folder. The cards look the same, so the screen stays as it is
    async Task ChangePages(object what) { string kind = pKind; prints[kind] = await Api.Post<PrintSet>($"/api/prints/{kind}/change", what); }
    /// The costume of one card, or all that are not there yet (null)
    async Task DrawCostumes(int? i = null) { string kind = pKind; var work = Api.Post<Started>($"/api/prints/{kind}/draw", i == null ? new { scene = CardScene() } : (object)new { i, scene = CardScene() }); await Task.WhenAny(work, Task.Delay(600)); await Poll(); await work; await Poll(); DrawPrints(); }
    async Task StopCostumes(int? i = null) { await Api.Do($"/api/prints/{pKind}/stop", i == null ? new { } : (object)new { i }); await Poll(); DrawPrints(); }
    Job Drawing(PrintCard c) => Costumes.FirstOrDefault(j => j.print.kind == pKind && j.print.i == c.i);
    /// How far the costumes are, with the one that is being drawn now
    FrameworkElement CostumesNow(int all, int ready)
    {
        string kind = pKind; var head = T("", "text", 14, true); var now = Soft(" "); var (track, fill) = Track(); var pic = new Image(); AutomationProperties.SetName(pic, "Live preview"); var frame = Frames(pic); string on = null;
        var mat = Mat(pic); mat.Width = 92; mat.Height = 118; mat.Margin = new Thickness(0, 0, 14, 0); DockPanel.SetDock(mat, Dock.Left); var stop = B(Glyph.With("Stop"), async () => { if (Dialog.Sure("Stop drawing costumes? The ones that are ready stay on their cards.", "Stop")) await StopCostumes(); }, "", "Stops all costumes that are being drawn or waiting"); AutomationProperties.SetName(stop, "Stop costumes"); stop.HorizontalAlignment = HorizontalAlignment.Left;
        var box = Note(new DockPanel { Children = { mat, Col(8, head, now, track, stop) } });
        Follow(box, async () =>
        {
            var live = Costumes.Where(j => j.print.kind == kind && j.Live).OrderBy(j => j.place).ToList(); if (live.Count == 0) return; var j = live[0]; if (on != j.id) { on = j.id; pic.Source = null; frame = Frames(pic); }
            string card = prints.TryGetValue(kind, out var p) ? p.cards.FirstOrDefault(c => c.i == j.print.i)?.title : null; head.Text = $"Drawing costumes: {ready} of {all} ready. {LeftOf(live.Sum(x => x.left))} left"; now.Text = $"{card}, {j.title}: {Stage(j).ToLowerInvariant()}";
            Glide.Width(fill, track.ActualWidth * (ready + Part(j) / 100) / Math.Max(1, all)); await frame(j);
        });
        return box;
    }
    void DrawPrints()
    {
        if (!prints.TryGetValue(pKind, out var p) || p?.cards == null)
        {
            printBox.Content = Scroll(Col(12, H2(pKind == "deck" ? "Make a deck of cards" : pKind == "trade" ? "Make trading cards" : "Make a calendar"), T(pKind == "deck" ? "Your characters as jacks, queens, kings and jokers, on cards of the usual size." : pKind == "trade" ? "A card for each character: a picture, a rarity, five numbers and their bio." : "Twelve pages, each with one of your characters."), Soft("Choose on the left, and press Make. After that you can change every single card, and save everything as pictures and as pages to print."))); return;
        }
        int wide = pKind == "year" ? (p.wide ? 330 : 236) : 168; double high = pKind == "year" ? (p.wide ? 233 : 334) : 235; var rows = new WrapPanel(); var dressed = p.cards.Where(c => c.costume).ToList(); int busy = dressed.Count(c => Drawing(c)?.Live == true), ready = dressed.Count(c => c.dressed && Drawing(c)?.Live != true), left = dressed.Count - busy - ready;
        foreach (var c in p.cards)
        {
            var j = Drawing(c); bool live = j?.Live == true, bad = c.gone || j?.status == "failed"; string say = c.gone ? "The picture is gone" : live ? "Waiting" : bad ? "Not drawn" : c.costume && !c.dressed ? "Not drawn yet" : string.IsNullOrEmpty(c.name) ? c.title : c.name;
            var under = One(say, bad ? "bad" : c.costume && !c.dressed ? "lemon" : "soft", 12); under.HorizontalAlignment = HorizontalAlignment.Center; var (track, fill) = Track(); track.Visibility = live ? Visibility.Visible : Visibility.Hidden; track.Height = fill.Height = 4;
            if (live) Follow(under, () => { var x = Costumes.FirstOrDefault(y => y.id == j.id); if (x?.Live != true) return; under.Text = Stage(x); Glide.Width(fill, track.ActualWidth * Part(x) / 100); });
            var b = B(Col(4, Pics.Show(PrintUrl(p, c, wide * 2), wide * 2, high, c.title), under, track), () => PrintDialog(c.i), "card", c.title + (string.IsNullOrEmpty(c.name) ? "" : ", " + c.name)); b.Width = wide + 12; b.Margin = new Thickness(0, 0, 8, 8); AutomationProperties.SetName(b, c.title); rows.Children.Add(b);
        }
        bool pages = pKind != "year"; var name = Late(p.name ?? "", v => Run(() => pKind == "deck" ? ChangePages(new { name = v }) : ChangePrint(new { name = v }))); name.Width = 190; AutomationProperties.SetName(name, "Name"); name.ToolTip = "The name of the folder it is saved in" + (pKind == "trade" ? ", and of the set on the cards" : "");
        var many = new ContentControl { Focusable = false }; var lies = new ContentControl { Focusable = false }; void fits() // only these depend on the paper and on how the cards lie
        {
            var now = prints[pKind]; bool own = now.lie == "own"; int most = own ? now.own.Count : now.paper == "Letter" || now.lie == "up" ? 4 : 6; var per = Pick(new[] { ("0", "As many as fit") }.Concat(Enumerable.Range(1, 9).Select(n => (n + "", n > most && !own ? $"{n} (not for Cricut)" : n + ""))), now.per + "", v => Run(() => ChangePages(new { per = int.Parse(v) })), "Cards per page"); per.Width = 150;
            many.Content = Bar(Label("Cards per page", $"For the pages to print and for Cricut. The cards always stay 63 x 88 mm, at 300 dpi. " + (own ? $"For Cricut it is {most}, from your own arrangement" : $"As many as fit: 9 on a page to print, and {most} for Cricut, because Design Space can print and cut only a part of the paper")), per);
            var lie = Pick(new[] { ("side", "On their side"), ("up", "Upright"), ("diamond", "Diamond"), ("own", "My arrangement") }, now.lie, v => Run(async () => { await Task.Delay(1); if (v == "own" && !(prints[pKind].own?.Count > 0)) { await ArrangeCards(); fits(); } else await page(new { lie = v }); }), "Cards for Cricut"); lie.Width = 150;
            lies.Content = Bar(Label("Cards for Cricut", "How the cards lie on the pages of Export for Cricut. On their side: up to 6 on A4 and 4 on Letter. Upright: up to 4. Diamond: one card, pairs in the middle, and one again. My arrangement: where you put them with Arrange. On the pages of Save set they always stand upright"), lie, B(T("Arrange"), async () => { if (await ArrangeCards()) fits(); }, "", "Put the cards on the page yourself: drag, turn, add or take off"));
        }
        async Task page(object what) { await ChangePages(what); fits(); }
        var paper = Pick(new[] { ("A4", "A4"), ("Letter", "Letter") }, p.paper, v => Run(() => pages ? page(new { paper = v }) : ChangePrint(new { paper = v })), "Paper"); paper.Width = 90; ComboBox back = null, edge = null;
        if (pages) { fits(); back = Pick(Backs, p.back, v => Run(() => ChangePrint(new { back = v })), "Colour of the back"); back.Width = 120; edge = Pick(new[] { ("sheet", "One pattern"), ("frame", "With a frame"), ("full", "To the edge") }, p.edge == "frame" || p.edge == "full" ? p.edge : "sheet", v => Run(() => ChangePrint(new { edge = v })), "Edge of the back"); edge.Width = 130; }
        var failed = Costumes.Where(j => j.print.kind == pKind && j.status == "failed").ToList(); var draw = left == 0 ? null : B(T(left == dressed.Count ? $"Draw {Many(left, "costume")}" : $"Draw {left} more", "dark", 14, true), () => DrawCostumes(), "main", "Draws the characters on these cards in their costume. You can stop at any time", Ready);
        printBox.Content = Keep(Col(12, Bar(H2(pKind == "deck" ? "Playing cards" : pKind == "trade" ? "Trading cards" : $"Calendar {p.year}"), Label("Name", name.ToolTip as string), name, Label("Paper", "For the pages to print"), paper, pages ? many : null, pages ? lies : null, back == null ? null : Label("Back", "The back of the cards. One pattern: it covers the whole area of the cards on the sheet, so nobody sees it when a sheet went through the printer a little askew. With a frame, To the edge: every card has a back of its own, with a star in the middle"), back, edge, Fit(B("Save set", () => SavePrints(busy + left), "main", "Saves every card as a picture, and the pages to print as a PDF"), "Save set"), pKind == "year" ? null : Fit(B(T("Export for Cricut"), () => CutPrints(busy + left), "", "Makes pages for Print Then Cut: the machine cuts out every card"), "Export for Cricut"), pKind == "year" ? null : B(T("Export as PDF"), () => PdfPrints(busy + left), "", "All cards in one PDF, with the backs if you want, to print or to share")),
            busy > 0 ? CostumesNow(busy + ready, ready) : null, left == 0 ? null : Note(Col(8, T(failed.Count > 0 ? $"{Many(failed.Count, "costume")} could not be drawn: {failed[0].error}" : $"{Many(left, "card")} {(left == 1 ? "is" : "are")} meant to have a costume that is not drawn yet. Click a card to put somebody else on it first.", failed.Count > 0 ? "bad" : "text"), Bar(draw))),
            Soft("Click a card to see it large and to change it."), rows), "prints:" + pKind);
    }
    /// An export that is there already: true = make a new one. how: save or cricut; show: what the window said after that export
    async Task<bool> Afresh(string how, Action<PrintSaved> show)
    {
        var was = await Api.Get<PrintMade>($"/api/prints/{pKind}/made/{how}"); if (string.IsNullOrEmpty(was?.folder)) return true; bool go = false, see = false, keep = was.same && !was.changed; TextBlock word(string text, bool main) => main ? T(text, "dark", 14, true) : T(text); string kind = how == "cricut" ? "exported" : "saved";
        var at = DateTimeOffset.FromUnixTimeMilliseconds((long)(was.at * 1000)).LocalDateTime; string when = at.ToString("d MMMM, HH:mm", System.Globalization.CultureInfo.InvariantCulture), set = pKind == "year" ? "calendar" : "cards";
        new Dialog($"Already {kind}", d => Col(14, T(!was.same ? $"There is an export with this name from {when}. It may be of other {(pKind == "year" ? "pages" : "cards")}, or from an older version of the app." : was.changed ? $"You {kind} this {set} on {when}, and something has changed since then: the cards, the settings, or how the app makes the pages." : $"You {kind} {(pKind == "year" ? "this" : "these")} {set} on {when}. Nothing has changed since then."),
            Soft("Folder: " + System.IO.Path.GetFileName(was.folder) + ". A new export gets a folder of its own, and this one stays."), Bar(B(word(how == "cricut" ? "Show the export" : "Show the folder", keep), () => { see = true; d.Close(); }, keep ? "main" : "", "Shows what is there already"), B(word(how == "cricut" ? "Export again" : "Save again", !keep), () => { go = true; d.Close(); }, keep ? "" : "main", "Makes it anew"), B("Cancel", () => d.Close()))), 520).ShowDialog();
        if (see) { if (was.got != null && how == "cricut") show(was.got); else await Api.Do("/api/prints-folder", new { was.folder }); } return go;
    }
    async Task SavePrints(int undrawn)
    {
        if (!await Afresh("save", null)) return;
        if (undrawn > 0 && !Dialog.Sure($"{Many(undrawn, "costume")} {(undrawn == 1 ? "is" : "are")} not drawn yet. Those cards are saved with the picture they have now, or without one. Save anyway?", "Save")) return;
        Toast("Saving. This takes a few seconds."); var r = await Api.Post<PrintSaved>($"/api/prints/{pKind}/save");
        new Dialog("Saved", d => Col(12, T(pKind == "year" ? "Every month is a picture, and Pages to print.pdf has all twelve." : $"{Many(r.cards, "card")}, each as a picture with round corners, and as {Many(r.pages, "page")} to print with lines that show where to cut. The pages are also there as pictures without a background."),
            Soft(pKind == "year" ? "Print at 100%, not \"fit to page\", for the best sharpness." : "Print Pages to print.pdf at 100%, not \"fit to page\", so the cards are 63 x 88 mm. For backs, put the pages in again and print Backs to print.pdf on the other side: it is the same for every page."), Bar(B("Open folder", () => Api.Do("/api/prints-folder", new { r.folder }), "main"), B("Close", () => d.Close())))).ShowDialog();
    }
    public class CardsPdf { public string file, folder, sheet, backs; public int cards, pages; }
    /// All cards in one PDF: how they lie, and where the backs go
    async Task PdfPrints(int undrawn)
    {
        var last = await Api.Get<CardsPdf>("/api/prints-pdf"); string sheet = last.sheet, backs = last.backs; bool go = false; bool a4 = prints[pKind].paper == "A4"; string short_ = a4 ? "A4" : "US Letter"; if (sheet == "jig" && !a4) sheet = "cricut";
        var note = new ContentControl { Focusable = false }; void told() => note.Content = Soft(sheet == "jig" ? "For your jig on the mat: 6 cards on a page, where the jig cuts them. The edge of every card goes on for 1 mm, so no white shows." : "Design Space can't open a PDF. To let it print the cards too, use Export for Cricut."); told();
        new Dialog("Export as PDF", d => Col(12, Field("Pages", Pick((a4 ? new[] { ("jig", "A4, for the jig") } : new (string, string)[0]).Concat(new[] { ("cricut", $"{short_}, as for Cricut"), ("close", $"{short_}, close together"), ("one", "One card on every page") }), sheet, v => { sheet = v; told(); }, "Pages"), "For the jig: a sheet of A4 lies in a frame on the mat, and the machine cuts 6 cards at fixed places, without marks. As for Cricut: the places you chose under Cards for Cricut. Close together: up to 9 on a page, or what you chose under Cards per page. One card on every page: each page is 63 x 88 mm, for a print shop or to share"),
            Field("Backs", Pick(new[] { ("each", "Behind every page"), ("apart", "In a PDF of their own"), ("none", "No backs") }, backs, v => backs = v, "Backs"), "Behind every page: for a printer that prints both sides by itself. In a PDF of their own: when you turn the paper over yourself"),
            undrawn == 0 ? null : Soft($"{Many(undrawn, "costume")} {(undrawn == 1 ? "is" : "are")} not drawn yet. Those cards get the picture they have now, or none."),
            note, Bar(B("Export", () => { go = true; d.Close(); }, "main"), B("Cancel", () => d.Close()))), 460).ShowDialog();
        if (!go) return; Toast("Making the PDF. This takes a few seconds."); var r = await Api.Post<CardsPdf>($"/api/prints/{pKind}/pdf", new { sheet, backs });
        new Dialog("The PDF is ready", d => Col(12, T($"{Many(r.cards, "card")} on {Many(r.pages, "page")}{(r.backs == "each" ? ", with the backs behind every page" : r.backs == "apart" ? ", and the backs in a PDF of their own" : "")}: {System.IO.Path.GetFileName(r.file)}."),
            Soft(r.sheet == "one" ? "Every page is as large as a card: 63 x 88 mm, at 300 dpi." : "Print it at 100%, not \"fit to page\", so the cards are 63 x 88 mm." + (r.sheet == "jig" ? " Put the sheet in the jig with the cards facing up, and its top left corner in the top left corner of the frame." : "") + (r.backs == "each" ? " For both sides at once, choose to turn the paper over on its long edge." : r.backs == "apart" ? " Turn the sheets over like a page in a book, and print the backs on every one." : "")),
            Bar(B(T("Open the PDF", "dark", 14, true), () => Api.Do("/api/prints-folder", new { r.file }), "main"), B("Open folder", () => Api.Do("/api/prints-folder", new { r.folder })), B("Close", () => d.Close())))).ShowDialog();
    }
    async Task CutPrints(int undrawn)
    {
        if (!await Afresh("cricut", ShowCut)) return;
        if (undrawn > 0 && !Dialog.Sure($"{Many(undrawn, "costume")} {(undrawn == 1 ? "is" : "are")} not drawn yet. Those cards are saved with the picture they have now, or without one. Export anyway?", "Export")) return;
        Toast("Making the pages. This takes a few seconds."); var r = await Api.Post<PrintSaved>($"/api/prints/{pKind}/cricut"); ShowCut(r);
    }
    /// What to do in Design Space with the pages
    void ShowCut(PrintSaved r)
    {
        var place = r.places[0]; Task<LinedUp> backs() => Api.Post<LinedUp>($"/api/prints/{pKind}/backs", new { r.folder, place });
        var state = new ContentControl { Focusable = false }; void said() => state.Content = Soft(place.lined == "yes" ? "The backs are lined up for your printer." : place.lined == "near" ? "The backs use what you measured for another arrangement. For the best result, line them up for this one too." : "Not lined up yet. Every printer moves the second side a little, so do this once before you print a whole deck."); said();
        string spot(ExportFile f) => f.x == 0 && f.y == 0 ? "" : $", {N(f.x)} cm from the left and {N(f.y)} cm from the top";
        new Dialog("Ready for Design Space", d => Col(12, T($"{Many(r.cards, "card")}{(r.spare == 0 ? "" : pKind == "deck" ? $" and {Many(r.spare, "spare joker")}" : $" and {Many(r.spare, "second copy", "second copies")}")} on {Many(r.pages, "page")} of {r.paper}. {(r.pages > 1 ? "Every page has the same size, so set the same width for all of them. " : "")}The machine cuts out every card at 63 x 88 mm."),
            H3("1. Print the cards"), T($"In Design Space, choose the page size {r.paper} for Print Then Cut. Upload a page as Print Then Cut, set this width and put it in this place on the paper. Print it, but don't cut yet."), r.places.Select(p => T($"{p.name}: {N(p.w)} cm wide  ({N(p.h)} cm high){spot(r.files[0])}", "lemon", 15, true)),
            H3("2. Print the backs"), T($"Print them from here, not from Design Space. Turn the printed {(r.pages > 1 ? "sheets" : "sheet")} over like a page in a book, so the top stays at the top, and put {(r.pages > 1 ? "them" : "it")} in the printer the same way every time.{(r.pages > 1 ? $" All backs are the same: print {r.pages} copies." : "")}"), state,
            Bar(B("Line up the backs", async () => { place.lined = (await LineUp(r, place, await backs())) ?? place.lined; said(); }, place.lined == "yes" ? "" : "main", "Measures how far your printer moves the second side, and corrects it"), B("Print the backs", async () => PrintPage(await backs(), false), "", "Prints a back behind every card, at real size and corrected for your printer")),
            H3("3. Cut"), T("Put the sheet on the mat with the cards facing up, and cut it in Design Space."), Soft("Is the cut not along the edge of the front? That is the machine: in Design Space, choose Calibration in the menu, and then Print Then Cut. Do that before you line up the backs."),
            Bar(B("Open folder", () => Api.Do("/api/prints-folder", new { r.folder }), "main"), B("Close", () => d.Close()))), 640).ShowDialog();
    }
    /// A page as large as the paper, straight to the printer
    void PrintPage(LinedUp r, bool test)
    {
        const double cm = 96 / 2.54; var d = new PrintDialog(); bool letter = r.w > 21.3; try { d.PrintTicket.PageOrientation = System.Printing.PageOrientation.Portrait; d.PrintTicket.PageMediaSize = new System.Printing.PageMediaSize(letter ? System.Printing.PageMediaSizeName.NorthAmericaLetter : System.Printing.PageMediaSizeName.ISOA4); } catch (Exception e) { Program.Log(e); }
        if (d.ShowDialog() != true) return; d.PrintDocument(WholePage(test ? r.test : r.backs, r.w * cm, r.h * cm).DocumentPaginator, test ? "Test sheet, back" : r.file); Toast("Sent to the printer at real size.");
    }
    public static System.Windows.Documents.FixedDocument WholePage(string file, double w, double h)
    {
        var doc = new System.Windows.Documents.FixedDocument(); doc.DocumentPaginator.PageSize = new Size(w, h); var p = new System.Windows.Documents.FixedPage { Width = w, Height = h, Background = Brushes.White };
        p.Children.Add(new Image { Source = Pics.Decode(System.IO.File.ReadAllBytes(file), 0), Width = w, Height = h, Stretch = Stretch.Fill }); var c = new System.Windows.Documents.PageContent(); ((System.Windows.Markup.IAddChild)c).AddChild(p); doc.Pages.Add(c); return doc;
    }
    /// The test sheet: what is read on it corrects every sheet of backs after that. Returns whether the backs are lined up now
    async Task<string> LineUp(PrintSaved r, CutPlace place, LinedUp at)
    {
        await Task.Delay(1); string now = at.lined; var body = new ContentControl { Focusable = false };
        void fill()
        {
            var typed = Enumerable.Range(0, at.cards).Select(i => new[] { "", "" }).ToArray(); string link = System.IO.Path.Combine(at.folder, "Line up the backs");
            FrameworkElement card(int i)
            {
                string letter = i == 0 ? "A" : "B"; TextBox box(int k, string what) { var t = Box("", v => typed[i][k] = v, "mm"); t.Width = 80; AutomationProperties.SetName(t, $"Card {letter}, {what}"); return t; }
                var name = T("Card " + letter, "text", 14, true); name.Width = 60; name.VerticalAlignment = VerticalAlignment.Center; return Bar(name, Soft("left edge"), box(0, "left edge"), Soft("top edge"), box(1, "top edge"));
            }
            async Task save()
            {
                var read = typed.Select((row, i) => row.Select((v, k) => Read(v.Replace("+", "").Trim(), $"Card {(i == 0 ? "A" : "B")}, {(k == 0 ? "left" : "top")} edge", -6, 6)).ToArray()).ToArray();
                at = await Api.Post<LinedUp>($"/api/prints/{pKind}/backs", new { r.folder, place, read, at.sheet }); now = at.lined; fill(); Toast("Saved. Every sheet of backs is corrected from now on.");
            }
            async Task again() { if (!Dialog.Sure("Forget what was measured for this paper? The backs are then printed without a correction, until you measure again.", "Start again")) return; at = await Api.Post<LinedUp>($"/api/prints/{pKind}/backs", new { r.folder, place, again = true }); now = at.lined; fill(); }
            var look = new Image { Source = Pics.Decode(System.IO.File.ReadAllBytes(at.example), 0), Width = 250, HorizontalAlignment = HorizontalAlignment.Left }; AutomationProperties.SetName(look, "Example of a cut card");
            body.Content = Col(12, T(at.sheet < 2 ? "You do this once for your printer. It takes one sheet of the paper you use for the cards." : $"Saved. Test sheet {at.sheet} has the correction in it, and finer bars. Print and cut it to check: when every number is 0, or nearly, you are done. You can also stop here."),
                H3("1. Print the front"), T($"In Design Space, upload \"{at.front.Split(new[] { " - SET" }, StringSplitOptions.None)[0]}\" as Print Then Cut, with the same width and place as the cards: {N(place.w)} cm wide, {N(r.files[0].x)} cm from the left and {N(r.files[0].y)} cm from the top. Print it, but don't cut yet."), Bar(B("Open folder", () => Api.Do("/api/prints-folder", new { folder = link }))),
                H3("2. Print the back"), T("Turn the sheet over like a page in a book, put it in the printer the way you always will, and print the other side from here."), Bar(B($"Print the back of test sheet {at.sheet}", () => PrintPage(at, true), "main", "Prints the bars, at real size")),
                H3("3. Cut and read"), T($"Cut the sheet with the front facing up. Take {(at.cards > 1 ? "cards A and B" : "card A")} and look at the back, with the letter upright. At the left edge and at the top edge, find the last bar that still touches the edge, and type its number. In this example it is 1 at the left edge and -0.5 at the top edge."), look,
                Col(6, Enumerable.Range(0, at.cards).Select(card).ToArray()), Bar(B("Save the correction", save, "main", "Corrects every sheet of backs from now on"), at.lined == "" ? null : B("Start again", again, "", "Forgets what was measured")));
        }
        fill(); new Dialog("Line up the backs", d => Col(12, new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, MaxHeight = Math.Max(300, ActualHeight * .75), Padding = new Thickness(0, 0, 10, 0), Content = body }, Bar(B("Close", () => d.Close()))), 640).ShowDialog(); return now;
    }
    /// One card, large, with what can be changed about it
    void PrintDialog(int i)
    {
        if (!prints.TryGetValue(pKind, out var p) || !(p.cards.FirstOrDefault(x => x.i == i) is PrintCard c)) return; string url = PrintUrl(p, c, pKind == "year" ? 1000 : 744);
        if (i < 0 || string.IsNullOrEmpty(c.name) && !c.gone) { Whole(url, c.title); return; }
        new Dialog(c.title, d =>
        {
            async Task to(object what) { d.Close(); await ChangePrint(what); PrintDialog(i); } // open again, with the new picture
            async Task pick(bool dress) { var f = await PickSticker("Choose a character for this card"); if (f != null) await to(new { i, f, costume = dress }); }
            var pic = Pics.Show(url, 744, 520, c.title); pic.Width = pKind == "year" && p.wide ? 640 : 370; var j = Drawing(c);
            return Col(12, pic, T(c.name + (j?.Live == true ? ". " + Stage(j) + "." : j?.status == "failed" ? ". The costume could not be drawn: " + j.error : c.costume && !c.dressed ? ". The costume is not drawn yet: change who is on the card, or draw it." : ""), "soft"),
                pKind != "trade" ? null : Field("Rarity", Pick(Same(new[] { "Common", "Rare", "Epic", "Legendary" }), c.rare, v => Run(() => to(new { i, rare = v })), "Rarity"), "The colour of the card. A rarer card has slightly higher numbers"),
                Bar(!c.costume ? null : j?.Live == true ? B(Glyph.With("Stop"), async () => { d.Close(); await StopCostumes(i); }, "", "Stops drawing this costume. The card stays as it was") : B(T(c.dressed ? "Draw again" : "Draw costume", "dark", 14, true), async () => { d.Close(); await DrawCostumes(i); }, "main", c.dressed ? "The same character and costume, drawn anew" : "Draws this character in the costume of the card", Ready), B(T("Somebody else"), () => to(new { i }), "", "Another character at random. Nothing is drawn yet"), B(T("Choose a character"), () => pick(c.costume), "", c.costume ? "They get the costume of this card when you press Draw costume" : "A picture from Characters"),
                    !c.costume ? null : B(T("Use a saved picture"), () => pick(false), "", "The picture as it is, without a costume"), B(T("Zoom"), () => { d.Close(); Whole(url, c.title); }, "plain"), B("Close", () => d.Close(), "plain")));
        }, pKind == "year" && p.wide ? 700 : 620).ShowDialog();
    }
}
