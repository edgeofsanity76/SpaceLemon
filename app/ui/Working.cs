// What is being made: the tiles and rows that every page with new pictures shares.
using System; using System.Collections.Generic; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Media;
using static U;

/// Tiles that look the same as the last time are used again. With hundreds of drafts, making them all anew at every change took long
class Shelf
{
    Dictionary<string, (string sig, FrameworkElement tile)> had = new Dictionary<string, (string, FrameworkElement)>(), now;
    public void Begin() => now = new Dictionary<string, (string, FrameworkElement)>();
    /// sig: everything the tile shows. Another sig: it is made anew
    public FrameworkElement Take(string id, string sig, Func<FrameworkElement> make)
    {
        var tile = had.TryGetValue(id, out var x) && x.sig == sig ? x.tile : make(); if (tile.Parent is Panel p) p.Children.Remove(tile); now[id] = (sig, tile); return tile;
    }
    public void End() { had = now; now = null; }
    public void Clear() => had.Clear();
}

partial class Studio
{
    /// Everything on this page that waits, in the order it is drawn, in small rows. The one that is being drawn has its own tile
    FrameworkElement Waiting(IEnumerable<Job> page)
    {
        var mine = page.ToList(); // four drafts to choose from are one row, until the first one is there
        var rows = mine.Where(j => j.status == "waiting" && !HasTile(j, mine)).GroupBy(j => j.Offered ? j.four : j.id).Select(g => g.OrderBy(j => j.place).ToList()).OrderBy(g => g[0].place).ToList(); if (rows.Count == 0) return null;
        string first = InLine().FirstOrDefault(j => j.status == "waiting")?.id; var all = new WrapPanel(); int n = 0;
        foreach (var g in rows.Take(60))
        {
            var j = g[0]; var ids = g.Select(x => x.id).ToList(); string name = (j.title ?? "") + (g.Count > 1 ? $" ({g.Count} drafts)" : ""), tip = $"{name}\n{j.theme}, {Rated(j.rating)}" + (j.held ? "\nWaits for the first picture of this character, to copy its clothes" : "");
            var number = T((++n).ToString(), "soft", 13); number.Width = 24; DockPanel.SetDock(number, Dock.Left); var text = One(name); text.ToolTip = tip;
            var next = B("Draw next", async () => { await Api.Do("/api/queue", new { next = ids }); await Poll(); }, "", "This one goes before everything else that waits. What is being drawn now is finished first", ids[0] != first);
            var stop = B("Stop", async () => { foreach (var id in ids) await Act(id, "cancel"); await Poll(); }, "", "Takes it out of the queue"); foreach (var b in new[] { stop, next }) { b.Width = 32; b.Height = 28; b.Margin = new Thickness(4, 0, 0, 0); DockPanel.SetDock(b, Dock.Right); }
            all.Children.Add(new Border { Width = 268, Margin = new Thickness(0, 0, 8, 8), Background = Brush("raise"), CornerRadius = new CornerRadius(8), Padding = new Thickness(10, 4, 5, 4), Child = new DockPanel { Children = { number, stop, next, text } } });
        }
        if (rows.Count > 60) { var more = Soft($"and {rows.Count - 60} more"); more.Margin = new Thickness(6, 8, 0, 8); all.Children.Add(more); }
        var box = new ScrollViewer { MaxHeight = 132, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, Content = all }; AutomationProperties.SetName(box, "Waiting");
        return Col(8, Join(T($"Waiting: {rows.Count}" + (Paused ? " (paused)" : ""), "text", 14, true), B(T("Queue"), QueueDialog, "", "Everything that waits, also from other pages: change the order, or pause")), box);
    }
    /// One that waits is only a row, unless its three brothers are there to choose from
    static bool HasTile(Job j, List<Job> page) => j.status != "waiting" || j.Offered && page.Any(x => x.four == j.four && x.Offered && x.status != "waiting");
    /// Changes when something on a page with new pictures looks different
    string WorkSig() => string.Join(",", Jobs.Select(j => j.id + j.status + j.held + j.seed + "." + j.rev)) + Preview + Paused + "|" + string.Join(",", InLine().Where(j => j.status == "waiting").Select(j => j.id));

    /// Puts the newest live picture of a job into pic, each time it is called
    Func<Job, Task> Frames(Image pic)
    {
        int shown = 0; bool loading = false;
        return async j =>
        {
            if (j.frame < shown) { shown = 0; pic.Source = null; } // it was started again
            if (!Preview || j.frame <= shown || loading) return; loading = true; int n = j.frame;
            try { var p = await Task.Run(async () => Pics.Decode(await Api.Bytes($"/img/live/{j.id}?n={n}"), 0)); shown = n; pic.Source = p; } catch (Exception) { /* it was just finished */ } finally { loading = false; }
        };
    }
    static (Border track, Border fill) Track() { var fill = new Border { Background = Brush("lemon"), CornerRadius = new CornerRadius(4), HorizontalAlignment = HorizontalAlignment.Left, Height = 8, Width = 0 }; return (new Border { Background = Brush("raise"), CornerRadius = new CornerRadius(4), Height = 8, Child = fill }, fill); }
    static string LeftOf(double s) => s < 50 ? "Under a minute" : $"About {Span(s)}";

    /// New pictures go before what waits already. Only there when something waits, and off again after every time
    bool drawNext;
    FrameworkElement NextTick()
    {
        var t = Tick("Draw these next", drawNext, v => drawNext = v, "On: the new pictures go before everything that waits already. What is being drawn now is finished first. Off: they join the end of the queue");
        Follow(t, () => { bool any = InLine().Any(j => j.status == "waiting"); if (!any) drawNext = false; t.IsChecked = drawNext; t.Visibility = any ? Visibility.Visible : Visibility.Collapsed; }); t.Visibility = Visibility.Collapsed; return t;
    }
    /// After Generate: the page goes to the top, where the new ones are
    async Task Sent() { drawNext = false; foreach (var k in new[] { "jobs", "walls", "wearlist" }) scrolls.Remove(k); await Poll(); }

    /// The options that are folded away, with a line that says which are in use. Built when it is opened: most pictures don't need them
    Expander Options(Func<List<string>> used, Func<FrameworkElement> rest)
    {
        string said() { var on = used(); return on.Count == 0 ? "Clothing, pose, actions, style and more. All of it is optional." : "In use: " + string.Join(", ", on) + "."; }
        var say = Soft(said()); say.Margin = new Thickness(0, 2, 0, 0); bool open = unfolded.Contains("options");
        var e = new Expander { Header = Col(0, T("More options", "text", 15, true), say), IsExpanded = open, Content = open ? rest() : null }; AutomationProperties.SetName(e, "More options"); say.Visibility = open ? Visibility.Collapsed : Visibility.Visible;
        e.Expanded += (s, a) => { if (a.OriginalSource != e) return; unfolded.Add("options"); say.Visibility = Visibility.Collapsed; if (e.Content == null) e.Content = rest(); };
        e.Collapsed += (s, a) => { if (a.OriginalSource != e) return; unfolded.Remove("options"); say.Text = said(); say.Visibility = Visibility.Visible; }; return e;
    }
    /// What stands under every form: a line of text, and then how many, Generate and Reset
    FrameworkElement FootOf(FrameworkElement say, FrameworkElement extra, FrameworkElement many, Button make, Button reset)
    {
        var name = T("Pictures", "soft", 13); name.VerticalAlignment = VerticalAlignment.Center; name.SetBinding(VisibilityProperty, new System.Windows.Data.Binding("Visibility") { Source = many }); many.Width = 46; many.HorizontalAlignment = HorizontalAlignment.Left; many.Margin = new Thickness(8, 0, 10, 0); reset.Margin = new Thickness(8, 0, 0, 0); make.HorizontalAlignment = HorizontalAlignment.Stretch; make.Width = double.NaN; make.Margin = new Thickness(0);
        foreach (var (e, side) in new (FrameworkElement, Dock)[] { (name, Dock.Left), (many, Dock.Left), (reset, Dock.Right) }) DockPanel.SetDock(e, side);
        return Col(8, say, extra, NextTick(), new DockPanel { Children = { name, many, reset, make } });
    }
}
