using System; using System.Collections.Generic; using System.Linq; using System.Text.RegularExpressions; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using System.Windows.Input; using System.Windows.Media;
using static U;

/// The full prompt of a picture, beside it, to check what the model was told
partial class Studio
{
    readonly Border wholeAsk = new Border { Cursor = Cursors.Arrow }; bool askOpen = true; // open: the prompt is beside the picture, until it is hidden
    static readonly Regex OfJob = new Regex(@"^/img/draft/([^?]+)"), OfFile = new Regex(@"^/img/full\?f=(.+)$");

    Grid wholeBox; readonly ContentControl wholeWork = new ContentControl { Focusable = false, Margin = new Thickness(0, 8, 0, 6), Visibility = Visibility.Collapsed }; Image watched; // what is being drawn, in the place of the large picture
    void Unwatch()
    {
        wholePic.Opacity = 1; if (watched == null) return; wholeBox.Children.Remove(watched); watched = null; wholeWork.Content = null; wholeWork.Visibility = Visibility.Collapsed; wholeText.Visibility = Visibility.Visible;
    }
    /// The large picture is drawn again: it shows that here, and then the new one. The old picture stays, faint, until the first look at the new one
    void Watch(string id)
    {
        Unwatch(); var job = Jobs.FirstOrDefault(x => x.id == id); if (job == null) { CloseWhole(); return; }
        var pic = watched = new Image { Stretch = Stretch.Uniform }; RenderOptions.SetBitmapScalingMode(pic, BitmapScalingMode.HighQuality); pic.SetBinding(RenderTransformProperty, new System.Windows.Data.Binding("RenderTransform") { Source = wholePic }); wholeBox.Children.Add(pic); wholePic.Opacity = .3;
        var (say, stop, retry, update) = Work(job, pic); say.Width = 380; foreach (var b in new[] { stop, retry }) if (b != null) { b.VerticalAlignment = VerticalAlignment.Top; b.Margin = new Thickness(12, 0, 0, 0); }
        var row = new StackPanel { Orientation = Orientation.Horizontal, Children = { say, stop } }; if (retry != null) row.Children.Add(retry); wholeText.Visibility = Visibility.Collapsed; wholeWork.Visibility = Visibility.Visible; ShowAsked(Draft(job)); whole.Focus(); bool ready = false;
        Follow(row, async () =>
        {
            if (watched != pic || ready) return; var j = Jobs.FirstOrDefault(x => x.id == id); if (j == null) { CloseWhole(); return; }
            if (j.Live) { await update(); if (watched == pic && pic.Source != null) wholePic.Opacity = 0; return; }
            ready = true; if (!j.Draft && !j.Done) { Unwatch(); wholePic.Opacity = .3; wholeText.Text = $"{j.title}: {(string.IsNullOrEmpty(j.error) ? "this did not work." : j.error)} Click to close"; return; }
            var was = wholePic.Source; ShowAsked(Draft(j)); Pics.Fill(wholePic, Draft(j), 0); for (int n = 0; n < 200 && watched == pic && wholePic.Source == was; n++) await Task.Delay(40); // the last look stays until the picture itself is here
            if (watched == pic) Unwatch();
        });
        wholeWork.Content = row;
    }

    /// The prompt that goes with the picture at this address, if it is a drawing
    void ShowAsked(string url)
    {
        ClearHeat(); wholeAsk.Child = null; var job = OfJob.Match(url); var file = OfFile.Match(url); if (!job.Success && !file.Success) return; string query = job.Success ? "job=" + job.Groups[1].Value : "f=" + file.Groups[1].Value;
        if (!Develop) { ShowBio(url, job.Success ? Jobs.FirstOrDefault(x => x.id == job.Groups[1].Value) : null); return; }
        if (!askOpen) { var open = B("Full prompt", () => { askOpen = true; ShowAsked(url); }, "", "Shows everything the model was told for this picture"); open.Margin = new Thickness(0, 14, 14, 0); open.VerticalAlignment = VerticalAlignment.Top; wholeAsk.Child = open; return; }
        var j = job.Success ? Jobs.FirstOrDefault(x => x.id == job.Groups[1].Value) : null; var inside = new ContentControl { Focusable = false };
        var hide = B("Hide the prompt", () => { askOpen = false; ShowAsked(url); }, "", "Leaves only the picture"); DockPanel.SetDock(hide, Dock.Right); bool can = j == null || !j.Live && j.kind != "anim", heat = askHeat && can; var other = B(T(heat ? "Prompt" : "Heatmap"), () => { askHeat = !heat; ShowAsked(url); whole.Focus(); }, "", heat ? "Back to the full prompt" : "Shows where on the picture each tag has its influence"); other.Margin = new Thickness(0, 0, 8, 0); other.Visibility = can ? Visibility.Visible : Visibility.Collapsed; DockPanel.SetDock(other, Dock.Right);
        var head = new DockPanel { Margin = new Thickness(0, 0, 0, 10), Children = { hide, other, H3(heat ? "Heatmap" : "Full prompt") } }; DockPanel.SetDock(head, Dock.Top);
        var pane = new Border { Width = 380, Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1, 0, 0, 0), Padding = new Thickness(14), Child = new DockPanel { Children = { head, new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false, Content = inside } } } };
        wholeAsk.Child = pane; if (heat) { FillHeat(inside, query, () => wholeAsk.Child == pane); return; }
        FillAsked(inside, query, j, async () =>
        {   // it is drawn right here, before everything else that waits
            await Api.Do("/api/queue", new { next = new[] { j.id } }); await Refresh(); if (wholeAsk.Child == pane) Watch(j.id);
        });
    }
    /// Without the prompt: who a new character is
    void ShowBio(string url, Job j)
    {
        if (j?.bio == null) return; if (!askOpen) { var open = B("Bio", () => { askOpen = true; ShowAsked(url); }, "", "Shows who this new character is"); open.Margin = new Thickness(0, 14, 14, 0); open.VerticalAlignment = VerticalAlignment.Top; wholeAsk.Child = open; return; }
        var hide = B("Hide the bio", () => { askOpen = false; ShowAsked(url); }, "", "Leaves only the picture"); DockPanel.SetDock(hide, Dock.Right);
        wholeAsk.Child = new Border { Width = 320, Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1, 0, 0, 0), Padding = new Thickness(14), Child = Col(10, new DockPanel { Children = { hide, H3("Bio") } }, BioOf(j), Soft("Who this new character is. It is saved with them.")) };
    }
    object BioOf(Job j) => BioLines(new[] { ("Age", j.bio.age), ("Height", j.bio.height + " cm"), ("Measurements", j.bio.figure + " cm"), ("Lives in", j.bio.home), ("Profession", j.bio.work), ("Likes", j.bio.likes), ("Extra info", j.bio.extra) }.Where(x => !string.IsNullOrEmpty(x.Item2)).Select(x => x.Item1 + ": " + x.Item2));
    /// The same for one that is still being drawn
    Button AskedButton(Job j) => !Develop ? null : B("Full prompt", () =>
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

    readonly Dictionary<string, string> fulls = new Dictionary<string, string>(); // the full prompt of a draft, changed but not drawn yet. It has the changes in redo in it too
    /// The text with what differs between two other prompts: what is gone, new, or has another influence
    static string Carry(string text, string was, string now)
    {
        string k(string x) => Bare(x).Trim().ToLower(); var a = PromptWords(was); var b = PromptWords(now); var have = PromptWords(text);
        foreach (var x in a.Where(x => b.All(y => k(y) != k(x)))) have.RemoveAll(y => k(y) == k(x));
        foreach (var x in b.Where(x => !a.Contains(x))) { int i = have.FindIndex(y => k(y) == k(x)); if (i >= 0) have[i] = x; else have.Add(x); }
        return string.Join(", ", have);
    }
    /// Other tags of the character, not drawn yet
    void SetOwn(Job j, string text) { if (fulls.TryGetValue(j.id, out var f)) fulls[j.id] = Carry(f, redo.TryGetValue(j.id, out var was) ? was : j.prompt, text); redo[j.id] = text; }
    void SetFull(Job j, string was, string text) { redo[j.id] = Carry(redo.TryGetValue(j.id, out var own) ? own : j.prompt, fulls.TryGetValue(j.id, out var f) ? f : was, text); fulls[j.id] = text; }

    /// j: a draft whose prompt can be changed here. drawn: what happens when it is drawn again
    async void FillAsked(ContentControl inside, string query, Job j, Func<Task> drawn)
    {
        Asked a; inside.Content = T("Looking it up", "soft", 13);
        try { a = await Api.Get<Asked>("/api/asked?" + query); } catch (Problem e) { inside.Content = T(e.Message, "soft", 13); return; }
        bool may = j != null && j.Draft && (string.IsNullOrEmpty(j.kind) || j.kind == "wall") && !j.whole && (j.group == null || j.group.Count == 0); FrameworkElement tags; Button again = null, reset = null;
        if (may)
        {
            string start() => fulls.TryGetValue(j.id, out var f) ? f : redo.TryGetValue(j.id, out var own) ? Carry(a.prompt, j.prompt, own) : a.prompt; string now = start(); TagPrompt box = null;
            void state() { bool other = string.Join(", ", PromptWords(now)) != string.Join(", ", PromptWords(a.prompt)); reset.IsEnabled = other; again.Content = T(other ? "Regenerate with this" : "Regenerate", "dark", 14, true); }
            again = B(T("Regenerate", "dark", 14, true), async () => { await Redraw(j); if (drawn != null) await drawn(); else await Refresh(); }, "main", "Draws it again with this prompt. You see it here while it is drawn");
            reset = B("Reset", () => { fulls.Remove(j.id); redo.Remove(j.id); now = a.prompt; FillAsked(inside, query, j, drawn); }, "", "Puts the prompt back as it was drawn");
            box = TagArea(now, 9, v => { SetFull(j, now, v); now = v; state(); }); box.Tall = 460; AutomationProperties.SetName(box, "Full prompt"); tags = box; state();
        }
        else { var w = new WrapPanel(); foreach (var x in PromptWords(a.prompt)) w.Children.Add(ReadChip(x)); tags = w; }
        FrameworkElement fixedTags(string text) { var w = new WrapPanel(); foreach (var x in PromptWords(text)) w.Children.Add(ReadChip(x)); return w; }
        var copy = B("Copy the prompt", () => { Clipboard.SetText(may && fulls.TryGetValue(j.id, out var f) ? f : a.prompt); Toast("Prompt copied."); }, "", "Copies the full prompt as text");
        string say = (a.exact ? "Exactly what the model was told, in this order." : "This picture is from before the app kept the full prompt. This is worked out from what was saved with it.") + (may ? " Change anything, then press Regenerate. \"Adult\" always stays." : "");
        var bio = j?.bio == null ? null : Fold("askbio", "Bio", "Who this new character is. It is saved with them", true, BioOf(j));
        // what the last check of the prompt found. x: a tag, what it is about, the tag it does not go with
        string why(List<string> x) => x[1] == "the place" && x[2] == "white background" ? "a place, and the page is white" : x[1] == "the place" ? "the background is " + x[2] : x[1] == "the rating" ? "not for this rating" : x[1] == "who they are" ? "the theme says " + x[2] : "does not go with " + x[2] + " (" + x[1] + ")";
        FrameworkElement rows(List<List<string>> all, bool warn) => Col(3, all.Select(x => { var t = T(TagText(x[0]) + "  ", warn ? "text" : "soft", 13); t.TextWrapping = TextWrapping.Wrap; t.Inlines.Add(new System.Windows.Documents.Run(why(x.Select(TagText).ToList())) { Foreground = Brush("soft"), FontSize = 12 }); return (UIElement)t; }).ToArray());
        var odd = a.odd == null || a.odd.Count == 0 ? null : Col(8, H3("These don't go together"), T("They say two things about the same part of the picture. The tags you choose always stay, so it is up to you which one goes.", "soft", 13), rows(a.odd, true));
        var left = a.left == null || a.left.Count == 0 ? null : Fold("askleft", $"Left out so it all fits ({a.left.Count})", "Tags that contradict the rest of this picture. They were not given to the model", false, rows(a.left, false));
        inside.Content = Col(10, bio, T(say, "soft", 13), odd, tags, Bar(again, reset, copy), left, string.IsNullOrEmpty(a.second) ? null : Col(8, H3("The second person"), fixedTags(a.second)), string.IsNullOrEmpty(a.negative) ? null : Col(8, H3("Negative prompt"), a.exact && a.yours ? T("First the basic negative prompt of the app, then the one from Advanced, or the one you gave this picture. The last group keeps everybody an adult.", "soft", 13) : null, fixedTags(a.negative)));
    }
}
