using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using static U;

public class PoseLook : PoseRead { public List<string> chosen; /* the ratings that were ticked by hand; null: from the tags */ public string look; public int points; }
public class PosesSaved { public int saved; }

/// The library of saved poses: choose one by eye, and bring in many from pictures at once
partial class Studio
{
    const int PosesAtOnce = 500; static readonly string[] PoseFiles = { ".png", ".jpg", ".jpeg", ".webp", ".bmp" };
    static List<string> PosePictures()
    {
        var o = new Microsoft.Win32.OpenFileDialog { Filter = "Pictures|*.png;*.jpg;*.jpeg;*.webp;*.bmp", Title = "Choose pictures, each with one clear figure", Multiselect = true };
        return o.ShowDialog(Current()) == true ? o.FileNames.ToList() : null;
    }
    static Window Current() => Application.Current.Windows.OfType<Window>().FirstOrDefault(w => w.IsActive) ?? Me;
    static List<string> PoseFolder()
    {
        var f = AskFolder("Choose the folder with pictures. Folders inside it count too."); if (f == null) return null; var got = new List<string>(); var todo = new Stack<string>(); todo.Push(f);
        while (todo.Count > 0 && got.Count < PosesAtOnce * 4)
            try { var d = todo.Pop(); got.AddRange(Directory.GetFiles(d).Where(x => PoseFiles.Contains(Path.GetExtension(x).ToLowerInvariant())).OrderBy(x => x, StringComparer.OrdinalIgnoreCase)); foreach (var x in Directory.GetDirectories(d)) todo.Push(x); }
            catch (Exception e) when (e is UnauthorizedAccessException || e is IOException) { } // a folder that may not be read is left out
        if (got.Count == 0) throw new Problem("There are no pictures in that folder. PNG, JPG, WebP and BMP can be read.");
        return got;
    }
    /// The file for the pose reader. A huge picture is made smaller first, the right way up
    static byte[] PoseBytes(string path)
    {
        var raw = File.ReadAllBytes(path);
        try
        {
            var frame = BitmapDecoder.Create(new MemoryStream(raw), BitmapCreateOptions.DelayCreation | BitmapCreateOptions.IgnoreColorProfile, BitmapCacheOption.None).Frames[0]; int big = Math.Max(frame.PixelWidth, frame.PixelHeight); if (big <= 4000 && raw.Length < 25_000_000) return raw;
            int turn = 0; try { if ((frame.Metadata as BitmapMetadata)?.GetQuery("/app1/ifd/{ushort=274}") is ushort o) turn = o == 3 ? 180 : o == 6 ? 90 : o == 8 ? 270 : 0; } catch (Exception e) when (e is NotSupportedException || e is ArgumentException || e is InvalidOperationException) { }
            var im = new BitmapImage(); im.BeginInit(); im.CacheOption = BitmapCacheOption.OnLoad; im.CreateOptions = BitmapCreateOptions.IgnoreColorProfile; im.StreamSource = new MemoryStream(raw); if (frame.PixelWidth >= frame.PixelHeight) im.DecodePixelWidth = Math.Min(3000, big); else im.DecodePixelHeight = Math.Min(3000, big); im.EndInit();
            BitmapEncoder to = frame.Format == System.Windows.Media.PixelFormats.Bgra32 ? (BitmapEncoder)new PngBitmapEncoder() : new JpegBitmapEncoder { QualityLevel = 92 }; to.Frames.Add(BitmapFrame.Create(turn == 0 ? (BitmapSource)im : new TransformedBitmap(im, new System.Windows.Media.RotateTransform(turn)))); var s = new MemoryStream(); to.Save(s); return s.ToArray();
        }
        catch (Exception e) when (e is NotSupportedException || e is FileFormatException || e is InvalidOperationException || e is ArgumentException || e is System.Runtime.InteropServices.COMException || e is OverflowException) { return raw; } // Windows can't open it, but the reader may
    }
    /// All saved poses as pictures, with importing and removing. click: what happens to the one that is clicked; again draws the list anew
    FrameworkElement PosePanel(List<PoseRow> mine, string say, Action<PoseRow, Func<Task>> click, UIElement last = null)
    {
        var gone = new HashSet<string>(); bool picking = false; string find = ""; var box = new ContentControl { Focusable = false }; var foot = new ContentControl { Focusable = false }; var head = new ContentControl { Focusable = false }; var room = new ScrollViewer { VerticalScrollBarVisibility = ScrollBarVisibility.Auto, MaxHeight = 480 };
        async Task again() { mine = await Api.Get<List<PoseRow>>("/api/poses"); draw(); }
        async Task import(List<string> files) { if (files != null && await ImportPoses(files) > 0) await again(); }
        List<PoseRow> shown() => mine.Where(x => (x.name + ", " + string.Join(", ", x.pose.tags ?? new List<string>())).IndexOf(find.Trim(), StringComparison.OrdinalIgnoreCase) >= 0).ToList();
        void feet() => foot.Content = picking ? Bar(B("Use for ratings", () => { if (PoseRatings(mine.Where(x => gone.Contains(x.name)).ToList())) { picking = false; gone.Clear(); Run(again); } }, "main", "Choose for which ratings the app may use the ticked poses by itself", gone.Count > 0), B(gone.Count == 0 ? "Remove" : $"Remove {gone.Count}", async () =>
            {
                if (!Dialog.Sure($"Remove {Many(gone.Count, "saved pose")}? Pictures made with them stay.", "Remove")) return;
                foreach (var n in gone.ToList()) await Api.Do("/api/poses/remove", new { name = n }); Toast($"{Many(gone.Count, "pose")} removed."); gone.Clear(); picking = false; await again();
            }, "", "Removes the ticked poses", gone.Count > 0), B("Tick all", () => { foreach (var x in shown()) gone.Add(x.name); draw(); }), B("Cancel", () => { picking = false; gone.Clear(); draw(); }))
            : Bar(last, mine.Count == 0 ? null : B("Choose several", () => { picking = true; draw(); }, "plain", "Tick poses, to remove them or to choose for which ratings they are used"));
        void draw()
        {
            var w = new WrapPanel(); foreach (var x in shown())
            {
                var name = T(x.name, "soft", 12); name.TextTrimming = TextTrimming.CharacterEllipsis; name.TextWrapping = TextWrapping.NoWrap; name.HorizontalAlignment = HorizontalAlignment.Center;
                var pic = new Border { Child = new PoseBoard(x.pose, 150, true) { HorizontalAlignment = HorizontalAlignment.Center }, Height = 150 }; FrameworkElement tile; string about = x.name + (x.pose.tags?.Count > 0 ? ": " + string.Join(", ", x.pose.tags) : "");
                string only = PoseUse(x.ratings); var under = only == "" ? name : (FrameworkElement)Col(2, name, new TextBlock { Text = only, FontSize = 11, Foreground = Brush("text"), HorizontalAlignment = HorizontalAlignment.Center }); if (only != "") about += ". " + only;
                if (picking) { tile = Tick(Col(4, pic, under), gone.Contains(x.name), v => { if (v) gone.Add(x.name); else gone.Remove(x.name); feet(); }, about); } else tile = B(Col(4, pic, under), () => click(x, again), "card", about);
                tile.Width = 170; tile.Margin = new Thickness(0, 0, 8, 8); AutomationProperties.SetName(tile, x.name); w.Children.Add(tile);
            }
            double at = room.VerticalOffset; room.Content = w; room.ScrollToVerticalOffset(at); box.Content = mine.Count == 0 ? Soft("You have no poses of your own yet. Import some from pictures, or press Save pose on a picture you made.") : w.Children.Count == 0 ? (object)Soft("No pose has that name or tag.") : room;
            head.Content = mine.Count == 0 ? null : Soft(Many(mine.Count, "saved pose") + ". " + (picking ? "Tick the ones to change or remove." : say)); feet();
        }
        draw(); var search = Box("", v => { find = v; draw(); }, "Find by name or tag"); AutomationProperties.SetName(search, "Find a pose");
        return Col(12, Bar(B(T("Import pictures", "dark", 14, true), () => import(PosePictures()), "main", "Choose many pictures at once. The app finds the pose in each of them"), B("Import a folder", () => import(PoseFolder()), "", "Every picture in a folder, and in the folders inside it")), mine.Count > 8 ? search : null, head, box, foot);
    }
    /// How strongly a picture follows a saved pose
    static FrameworkElement PoseWeight()
    {
        var says = Soft(""); void say(double v) => says.Text = $"{v:0.0#}: " + (v < .4 ? "low" : v < .6 ? "medium low" : v < .8 ? "medium high" : "high"); say(PoseBoard.Weight); says.VerticalAlignment = VerticalAlignment.Center; double sent = PoseBoard.Weight;
        var much = new Slider { Minimum = .3, Maximum = 1, Value = PoseBoard.Weight, Width = 220, TickFrequency = .05, IsSnapToTickEnabled = true, VerticalAlignment = VerticalAlignment.Center }; AutomationProperties.SetName(much, "Weight of the pose");
        var wait = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromMilliseconds(500) }; wait.Tick += (s, e) => { wait.Stop(); if (sent != much.Value) { sent = Math.Round(much.Value, 2); Run(() => Api.Do("/api/option", new { key = "pose_weight", value = sent })); } };
        much.ValueChanged += (s, e) => { say(e.NewValue); wait.Stop(); wait.Start(); };
        return Field("Weight of the pose", Bar(much, says), "Low: the pose is a hint, and the drawing is free. High: the figure is followed closely, which can make the drawing stiff");
    }
    /// The saved poses, to choose one
    public async Task<Pose> PoseLibrary()
    {
        await LoadPoses(); var mine = await Api.Get<List<PoseRow>>("/api/poses"); Pose got = null;
        new Dialog("My poses", d => PosePanel(mine, "Click a pose to use it.", (x, again) => { got = x.pose; d.Close(); }, B("Close", () => d.Close())), 790).ShowDialog(); return got;
    }
    /// When the app may choose this pose by itself: nothing to say when that is always
    string PoseUse(List<string> on) => on == null || Ratings.All(on.Contains) ? "" : on.Count == 0 ? "Only when you choose it" : string.Join(", ", on.Select(r => U.Rated(r))) + " only";
    static async Task<List<string>> SuitsTags(List<string> tags) => (await Api.Post<List<List<string>>>("/api/poses/ratings", new { tags = new[] { tags } }))[0];
    /// Which ratings a pose is for. They come from its tags, until one is ticked or unticked by hand. chosen: null = from the tags. says: looks at the tags again
    FrameworkElement PoseFor(List<string> chosen, Action<List<string>> set, Func<List<string>> tags, out Action says, bool small = false)
    {
        var box = new ContentControl { Focusable = false }; int turn = 0; var on = new HashSet<string>(chosen ?? new List<string>());
        void draw()
        {
            var ticks_ = new WrapPanel(); foreach (var r in Ratings) { var t = Tick(U.Rated(r), on.Contains(r), v => { turn++; if (v) on.Add(r); else on.Remove(r); chosen = Ratings.Where(on.Contains).ToList(); set(chosen); draw(); }, "New pictures with this rating can get this pose at random"); t.Margin = new Thickness(0, 2, small ? 8 : 14, 2); AutomationProperties.SetName(t, "Rating " + r); ticks_.Children.Add(t); }
            var back = chosen == null ? (FrameworkElement)T("From the tags", "soft", 12) : B(T("Back to the tags", "text", 12), () => { chosen = null; set(null); look(); }, "plain", "Works the ratings out from the tags again"); back.HorizontalAlignment = HorizontalAlignment.Left; box.Content = Col(2, ticks_, back);
        }
        void look() { if (chosen != null) return; int me = ++turn; Run(async () => { var got = await SuitsTags(tags()); if (me != turn || chosen != null) return; on.Clear(); on.UnionWith(got); draw(); }); }
        says = look; draw(); look(); return small ? box : Field("The app may choose it for", box, "New pictures with these ratings can get this pose at random. The app compares the tags of the pose with the words of your ratings and themes in Prompts. Tick or untick a rating to decide it yourself. With nothing ticked, the pose is only used when you choose it");
    }
    /// A tick for each rating
    FrameworkElement RatingTicks(HashSet<string> on) => Bar(Ratings.Select(r => (object)Tick(U.Rated(r), on.Contains(r), v => { if (v) on.Add(r); else on.Remove(r); })).ToArray());
    bool PoseRatings(List<PoseRow> rows)
    {
        var on = new HashSet<string>(Ratings.Where(r => rows.Any(x => x.ratings == null || x.ratings.Contains(r)))); bool done = false;
        new Dialog("Use for ratings", d => Col(12, Soft($"For which new pictures may the app choose {(rows.Count == 1 ? "this pose" : $"these {rows.Count} poses")} by itself? With nothing ticked, they are only used when you choose them."), RatingTicks(on),
            Bar(B("From their tags", async () => { await Api.Do("/api/poses/use", new { names = rows.Select(x => x.name).ToList(), auto = true }); done = true; d.Close(); }, "", "Works out the ratings of each pose from its tags and your words in Prompts"), B("Save", async () => { await Api.Do("/api/poses/use", new { names = rows.Select(x => x.name).ToList(), ratings = on.ToList() }); done = true; d.Close(); }, "main"), B("Cancel", () => d.Close()))), 460).ShowDialog(); return done;
    }
    /// A saved pose: its figure, tags and name
    public void EditPose(PoseRow x, Func<Task> again)
    {
        string name = x.name; var board = new PoseBoard(x.pose, 560); var on = x.auto ? null : x.ratings ?? Ratings.ToList(); Action says = null;
        new Dialog("Edit pose", d =>
        {
            async Task save()
            {
                if (name.Trim() == "") throw new Problem("Give the pose a name."); if (board.On.Count(v => v) < 5) throw new Problem("The pose needs at least 5 points.");
                await Api.Do("/api/poses/use", new { names = new[] { x.name }, ratings = on ?? new List<string>(), auto = on == null }); await Api.Do("/api/poses/change", new { x.name, pose = board.Pose(), @new = name.Trim() == x.name ? "" : name.Trim() }); d.Close(); await again(); Toast("The pose is saved.");
            }
            var side = Col(12, Field("Name of this pose", Box(name, v => name = v, "Name of this pose", 40)), PoseTags(board, true, () => says?.Invoke()), PoseFor(on, v => on = v, () => board.Tags, out says), Soft(PoseHelp), Tick("Arms and legs move along", true, v => board.Together = v), Bar(B("Mirror", board.Flip), B("Fit to page", board.Fit), B("Reset view", board.ResetView, "", "Shows the whole page again")),
                Bar(B("Save", save, "main"), B("Remove", async () => { if (!Dialog.Sure($"Remove the pose \"{x.name}\"? Pictures made with it stay.", "Remove")) return; await Api.Do("/api/poses/remove", new { x.name }); d.Close(); await again(); Toast("The pose is removed."); }, "", "Takes this pose out of My poses"), B("Cancel", () => d.Close()))); side.Width = 300;
            var mat = new Border { Child = board, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center, BorderBrush = Brush("line"), BorderThickness = new Thickness(1) }; DockPanel.SetDock(side, Dock.Right); return new DockPanel { Children = { side, mat } };
        }, 910).ShowDialog();
    }
    /// Finds the pose in every picture, lets the person check them, and saves the ticked ones. Gives how many were saved
    public async Task<int> ImportPoses(List<string> files)
    {
        int saved = 0, more = files.Count - PosesAtOnce; files = files.Take(PosesAtOnce).ToList(); bool stop = false; var rows = new List<(string file, PoseLook read, BitmapSource im, Func<string> name, Func<bool> on)>(); var bad = new List<string>(); var reasons = new List<string>(); string all = "";
        new Dialog("Import poses", d =>
        {
            var w = new WrapPanel(); var box = new ScrollViewer { Content = w, Height = 470, VerticalScrollBarVisibility = ScrollBarVisibility.Auto }; var say = Soft(""); var failed = Soft(""); failed.Visibility = Visibility.Collapsed; var bar = new ProgressBar { Maximum = files.Count, Height = 6 }; int done = 0; Button yes = null; var end = new ContentControl { Focusable = false };
            int ticked() => rows.Count(r => r.on());
            void count()
            {
                int n = ticked(); say.Text = done < files.Count && !stop ? $"Reading picture {done + 1} of {files.Count}. You can check the first ones meanwhile." : $"{Many(rows.Count, "pose")} found in {Many(done, "picture")}." + (more > 0 ? $" Only the first {PosesAtOnce} pictures were taken." : "");
                bar.Value = done; bar.Visibility = done < files.Count && !stop ? Visibility.Visible : Visibility.Collapsed; if (yes != null) { yes.Content = n == 1 ? "Save 1 pose" : $"Save {n} poses"; AutomationProperties.SetName(yes, (string)yes.Content); yes.IsEnabled = n > 0 && (stop || done == files.Count); }
                end.Content = stop || done == files.Count ? null : B("Stop reading", () => { stop = true; count(); }, "", "Keeps the poses that were found so far");
            }
            void add(string file, PoseLook r)
            {
                BitmapSource im = null; try { im = Pics.Decode(Convert.FromBase64String(r.look), 0); } catch (Exception e) when (e is NotSupportedException || e is FileFormatException || e is IOException) { }
                string name = Path.GetFileNameWithoutExtension(file).Replace('_', ' '); if (name.Length > 40) name = name.Substring(0, 40); bool on = r.points >= 12; var frame = new Border { Height = 176, HorizontalAlignment = HorizontalAlignment.Center };
                var tags = T("", "soft", 12); tags.TextWrapping = TextWrapping.Wrap; var fits = PoseFor(null, v => r.chosen = v, () => r.pose.tags ?? new List<string>(), out var look_, true); void show() { tags.Text = r.pose.tags?.Count > 0 ? string.Join(", ", r.pose.tags) : "No tags"; frame.Child = PoseOver(r, im, 176, 164); }
                show(); var tick = Tick(r.points >= 12 ? "Save" : "Save (check it)", on, v => { on = v; count(); }, r.points >= 12 ? "Save this pose" : "Only a part of the figure was found"); AutomationProperties.SetName(tick, "Save " + name);
                var look = B(frame, () => { AdjustPose(name, r, im); show(); look_(); }, "card", "Click to correct the pose"); AutomationProperties.SetName(look, "Correct " + name); var called = Box(name, v => name = v, "Name of this pose", 40); AutomationProperties.SetName(called, "Name of " + name);
                w.Children.Add(new Border { Child = Col(6, look, called, fits, tags, tick), Width = 180, Margin = new Thickness(0, 0, 10, 14) }); rows.Add((file, r, im, () => name, () => on));
            }
            async Task go()
            {
                foreach (var f in files)
                {
                    if (stop) break; string why = null;
                    try
                    {
                        if (new FileInfo(f).Length > 300_000_000) why = "too big"; else { var raw = await Task.Run(() => Convert.ToBase64String(PoseBytes(f))); var r = await Api.Post<PoseLook>("/api/pose/read", new { image = raw, look = true }); if (stop) break; add(f, r); }
                    }
                    catch (Problem e) { why = e.Message; } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { why = "can't be opened"; }
                    if (why != null) { bad.Add(Path.GetFileName(f)); reasons.Add(Path.GetFileName(f) + ": " + why); failed.Visibility = Visibility.Visible; failed.Text = $"{Many(bad.Count, "picture")} could not be used: " + string.Join(", ", bad.Take(6)) + (bad.Count > 6 ? $" and {bad.Count - 6} more" : "") + "."; failed.ToolTip = string.Join("\n", reasons.Take(40)); }
                    done++; count();
                }
                count();
            }
            yes = B("Save", async () =>
            {
                var send = rows.Where(r => r.on()).Select((r, i) => new { name = all.Trim() != "" ? $"{all.Trim()} {i + 1}" : r.name(), r.read.pose, ratings = r.read.chosen }).ToList(); if (send.Count == 0) return;
                saved = (await Api.Post<PosesSaved>("/api/poses/many", new { poses = send })).saved; d.Close(); Toast($"{Many(saved, "pose")} saved in My poses.");
            }, "main", "Saves the ticked poses in My poses"); d.Closed += (s, e) => stop = true; d.Loaded += (s, e) => Run(go); count();
            return Col(12, Soft("Only the pose is taken from a picture, and the picture itself is not kept. With several people in it, the largest one is used. Click a picture to correct its pose or its tags."), Field("One name for all (optional)", Box("", v => all = v, "For example Dance: they become Dance 1, Dance 2 and so on", 34)), Col(6, say, bar), box, failed, Bar(yes, end, B("Cancel", () => d.Close())));
        }, 830).ShowDialog();
        return saved;
    }
    /// The figure over the whole picture, or over the part around somebody who is small in it
    static PoseBoard PoseOver(PoseLook r, BitmapSource im, double high, double wide)
    {
        double x = r.place[0], y = r.place[1], w = Math.Max(r.place[2], .01), h = Math.Max(r.place[3], .01), left = x, top = y, right = x + w, bottom = y + h; // the picture, measured in pages
        if (Math.Max(w, h) > 2.2) { left = Math.Max(left, -.15); top = Math.Max(top, -.15); right = Math.Min(right, 1.15); bottom = Math.Min(bottom, 1.15); }
        foreach (var q in r.pose.points.Where(q => q != null)) { left = Math.Min(left, q[0] - .02); right = Math.Max(right, q[0] + .02); top = Math.Min(top, q[1] - .02); bottom = Math.Max(bottom, q[1] + .02); }
        double W = Math.Max(.05, right - left), H = Math.Max(.05, bottom - top); var seen = new Pose { w = W * r.pose.w, h = H * r.pose.h, points = r.pose.points.Select(q => q == null ? null : new[] { (q[0] - left) / W, (q[1] - top) / H }).ToList() };
        var b = new PoseBoard(seen, Math.Min(high, wide * seen.h / seen.w), true) { Picture = im, Place = new Rect((x - left) / W, (y - top) / H, w / W, h / H) }; b.Draw(); return b;
    }
    /// One pose over its picture, to drag the points that are not right
    void AdjustPose(string name, PoseLook r, BitmapSource im)
    {
        var board = new PoseBoard(r.pose, 560) { Picture = im, Place = new Rect(r.place[0], r.place[1], r.place[2], r.place[3]) }; board.Draw();
        new Dialog("Correct " + name, d =>
        {
            var side = Col(12, Soft(PoseHelp), Tick("Show the picture", true, v => { board.ShowPicture = v; board.Draw(); }), Bar(B("Reset view", board.ResetView, "", "Shows the whole page again")), PageOf(board), Tick("Arms and legs move along", true, v => board.Together = v), PoseTags(board, r.tagged), Bar(B("Done", () => { r.pose = board.Pose(); r.place = new[] { board.Place.X, board.Place.Y, board.Place.Width, board.Place.Height }; d.Close(); }, "main"), B("Cancel", () => d.Close()))); side.Width = 260;
            var mat = new Border { Child = board, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center, BorderBrush = Brush("line"), BorderThickness = new Thickness(1) }; DockPanel.SetDock(side, Dock.Right); return new DockPanel { Children = { side, mat } };
        }, 870).ShowDialog();
    }
}
