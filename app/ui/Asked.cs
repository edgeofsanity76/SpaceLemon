using System; using System.Collections.Generic; using System.Linq; using System.Text.RegularExpressions; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Input; using System.Windows.Media;
using static U;

/// The full prompt of a picture, beside it, to check what the model was told
partial class Studio
{
    readonly Border wholeAsk = new Border { Cursor = Cursors.Arrow }; bool askOpen = true; // open: the prompt is beside the picture, until it is hidden
    static readonly Regex OfJob = new Regex(@"^/img/draft/([^?]+)"), OfFile = new Regex(@"^/img/full\?f=(.+)$");

    /// The prompt that goes with the picture at this address, if it is a drawing
    void ShowAsked(string url)
    {
        wholeAsk.Child = null; var job = OfJob.Match(url); var file = OfFile.Match(url); if (!job.Success && !file.Success) return; string query = job.Success ? "job=" + job.Groups[1].Value : "f=" + file.Groups[1].Value;
        if (!askOpen) { var open = B("Full prompt", () => { askOpen = true; ShowAsked(url); }, "", "Shows everything the model was told for this picture"); open.Margin = new Thickness(0, 14, 14, 0); open.VerticalAlignment = VerticalAlignment.Top; wholeAsk.Child = open; return; }
        var j = job.Success ? Jobs.FirstOrDefault(x => x.id == job.Groups[1].Value) : null; var inside = new ContentControl { Focusable = false };
        var hide = B("Hide the prompt", () => { askOpen = false; ShowAsked(url); }, "", "Leaves only the picture"); DockPanel.SetDock(hide, Dock.Right); var head = new DockPanel { Margin = new Thickness(0, 0, 0, 10), Children = { hide, H3("Full prompt") } }; DockPanel.SetDock(head, Dock.Top);
        var pane = new Border { Width = 380, Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1, 0, 0, 0), Padding = new Thickness(14), Child = new DockPanel { Children = { head, new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, Content = inside } } } };
        wholeAsk.Child = pane; FillAsked(inside, query, j, CloseWhole);
    }
    /// The same for one that is still being drawn
    Button AskedButton(Job j) => B("Full prompt", () =>
    {
        var inside = new ContentControl { Focusable = false, MinHeight = 120 }; FillAsked(inside, "job=" + j.id, null, null);
        new Dialog("Full prompt of " + j.title, d => Col(14, new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, MaxHeight = Math.Max(240, ActualHeight * .6), Content = inside }, Bar(B(T("Close"), () => d.Close()))), 620).ShowDialog();
    }, "", "Shows everything the model is told for this picture");

    /// A tag that can only be read. A long group goes on over more lines, so all of it is there to check
    static FrameworkElement ReadChip(string tag)
    {
        double force = Force(tag); var t = T(TagText(tag), force < 1 ? "soft" : "text", 13); t.TextWrapping = TextWrapping.Wrap; t.Margin = new Thickness(9, 4, 9, 5);
        if (force != 1) t.Inlines.Add(new System.Windows.Documents.Run("  " + force.ToString("0.0#", System.Globalization.CultureInfo.InvariantCulture)) { Foreground = Brush("lemon"), FontSize = 11 });
        return new Border { Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(6), Margin = new Thickness(0, 0, 6, 6), Child = t };
    }

    /// j: a draft whose own tags can be changed here. drawn: what happens when it is drawn again
    async void FillAsked(ContentControl inside, string query, Job j, Action drawn)
    {
        Asked a; inside.Content = T("Looking it up", "soft", 13);
        try { a = await Api.Get<Asked>("/api/asked?" + query); } catch (Problem e) { inside.Content = T(e.Message, "soft", 13); return; }
        bool may = j != null && j.Draft && string.IsNullOrEmpty(j.kind) && !j.whole; string before = may ? (redo.TryGetValue(j.id, out var t) ? t : j.prompt) ?? "" : "";
        var own = PromptWords(before); string plain(string x) => Bare(x).Trim().ToLower(); var mine = new HashSet<string>(PromptWords(may ? j.prompt : "").Where(x => !Who.Contains(plain(x))).Select(plain));
        var tags = new WrapPanel(); Button again = null;
        void draw()
        {
            tags.Children.Clear(); var left = own.Where(x => mine.Contains(plain(x))).ToList(); var shown = new HashSet<string>();
            foreach (var x in PromptWords(a.prompt))
            {
                if (!mine.Contains(plain(x))) { tags.Children.Add(ReadChip(x)); continue; }
                var now = left.FirstOrDefault(y => plain(y) == plain(x)); if (now != null && shown.Add(plain(x))) tags.Children.Add(TagChip(now, own, changed, false)); // one that was taken out is gone
            }
            if (again != null) again.IsEnabled = string.Join(", ", own) != string.Join(", ", PromptWords(j.prompt));
        }
        void changed() { redo[j.id] = string.Join(", ", own); draw(); }
        if (may) again = B(T("Regenerate", "dark", 14, true), async () => { await Redraw(j); drawn?.Invoke(); await Refresh(); }, "main", "Draws it again with these tags");
        draw();
        FrameworkElement fixedTags(string text) { var w = new WrapPanel(); foreach (var x in PromptWords(text)) w.Children.Add(ReadChip(x)); return w; }
        var copy = B("Copy the prompt", () => { Clipboard.SetText(a.prompt); Toast("Prompt copied."); }, "", "Copies the full prompt as text");
        string say = (a.exact ? "Exactly what the model was told, in this order." : "This picture is from before the app kept the full prompt. This is worked out from what was saved with it.") + (may ? " Tags with a cross can be changed here. The app adds the others to every picture." : "");
        inside.Content = Col(10, T(say, "soft", 13), tags, Bar(again, copy), string.IsNullOrEmpty(a.second) ? null : Col(8, H3("The second person"), fixedTags(a.second)), string.IsNullOrEmpty(a.negative) ? null : Col(8, H3("Negative prompt"), a.exact && a.yours ? T("The one from Advanced, or the one you gave this picture. The app only adds the last group, which keeps everybody an adult.", "soft", 13) : null, fixedTags(a.negative)));
    }
}
