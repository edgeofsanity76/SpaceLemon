// The Advanced screen: another model, and LoRAs.
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Threading.Tasks; using System.Windows; using System.Windows.Automation; using System.Windows.Controls; using static U;

public class Lora { public string file, name, use, words, note; public bool on, missing; public double strength; }
public class GpuCard { public string id, name; public double gb; public bool old; }
public class AdvInfo { public List<GpuCard> cards; public string gpu, gpu_used; public bool gpu_stopped; public string standard, own, use; public bool found; public List<string> models; public List<Lora> loras; public Dictionary<string, double> cfg, cfg_usual; }

public class IdeaModel { public string file, name; }
public class IdeaInfo { public string use; public List<IdeaModel> models; public Dictionary<string, string> rules, standard; }

partial class Studio
{
    AdvInfo adv; NegativeInfo negative; IdeaInfo ideas; bool aOther; string aFind = "";
    static readonly (string key, string name, string tip)[] Guides = {
        ("character", "Characters", "Pictures without a background, and character cards"), ("scene", "With a background", "Characters with a background, scenes and wallpapers, and also outfits. The people in a group get 1 more"),
        ("detail", "Detailers", "Face, eyes, hands and the detailers you added"), ("edit", "Inpaint", "Redrawing a part of a picture in Edit") };
    /// CFG for each kind of drawing: a slider, and a button that puts the usual value back
    static FrameworkElement Guide(AdvInfo adv, string key, string name, string tip)
    {
        double usual = adv.cfg_usual[key], sent = adv.cfg[key]; var says = T("", "text", 14, true); says.Width = 34; says.VerticalAlignment = VerticalAlignment.Center;
        var much = new Slider { Minimum = 1.5, Maximum = 12, Value = sent, Width = 260, TickFrequency = .5, IsSnapToTickEnabled = true, SmallChange = .5, LargeChange = 1, VerticalAlignment = VerticalAlignment.Center, ToolTip = tip }; AutomationProperties.SetName(much, "CFG: " + name);
        var back = B($"Usual: {usual:0.0}", () => much.Value = usual, "", "Puts back the value that came with the app"); void say() { says.Text = $"{much.Value:0.0}"; back.IsEnabled = much.Value != usual; } say();
        var wait = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromMilliseconds(400) };
        wait.Tick += (s, e) => { wait.Stop(); double v = Math.Round(much.Value, 1); if (v != sent) Run(async () => { await Api.Do("/api/option", new { key = "cfg", kind = key, value = v }); sent = adv.cfg[key] = v; }); };
        much.ValueChanged += (s, e) => { say(); wait.Stop(); wait.Start(); };
        var label = T(name); label.Width = 140; label.VerticalAlignment = VerticalAlignment.Center; label.ToolTip = tip; return Bar(label, much, says, back);
    }
    static string Plainly(string file) => file == "waiIllustriousSDXL_v160.safetensors" ? "WAI Illustrious SDXL v16.0" : Path.GetFileNameWithoutExtension(file);

    async Task LoadAdvanced() { adv = await Api.Get<AdvInfo>("/api/advanced"); negative = await Api.Get<NegativeInfo>("/api/negative"); aOther = adv.own != ""; }
    async Task<Action> AdvancedView()
    {
        if (adv == null) await LoadAdvanced(); await LoadPoses(); var poses = await Api.Get<List<PoseRow>>("/api/poses");
        return () =>
        {
            async Task model(string m) { await Api.Do("/api/model", new { model = m }); await LoadAdvanced(); Render(); Toast("New pictures are drawn with " + Plainly(m == "" ? adv.standard : m) + "."); }
            var choose = Pick(new[] { ("", "Choose a model") }.Concat(adv.models.Where(x => x != adv.standard).Select(x => (x, Plainly(x)))), adv.own, v => { if (v != "" && v != adv.own) Run(() => model(v)); }, "Another model"); choose.Width = 380; choose.HorizontalAlignment = HorizontalAlignment.Left; choose.Visibility = aOther ? Visibility.Visible : Visibility.Collapsed;
            var other = Tick("Use another model", aOther, on => { aOther = on; choose.Visibility = on ? Visibility.Visible : Visibility.Collapsed; if (!on && adv.own != "") Run(() => model("")); }, "Off: the app draws with the WAI model it is designed for");
            string cardName(GpuCard x) { var same = adv.cards.Where(y => y.name == x.name && y.gb == x.gb).ToList(); return $"{x.name.Replace("NVIDIA ", "")}, {x.gb:0} GB" + (same.Count > 1 ? $" (card {same.IndexOf(x) + 1})" : ""); }
            object[] cardRows()
            {
                var all = adv.cards ?? new List<GpuCard>(); var fit = all.Where(x => !x.old).ToList(); var used = all.FirstOrDefault(x => x.id == adv.gpu_used); bool gone = adv.gpu != "" && all.All(x => x.id != adv.gpu);
                async Task use(string id) { try { await Api.Do("/api/gpu", new { id }); Toast(id == "" ? "The engine starts again and chooses the card itself." : $"The engine starts again on the {cardName(all.First(x => x.id == id))}."); } finally { await LoadAdvanced(); await Poll(); Render(); } }
                var pick = fit.Count < 2 && adv.gpu == "" ? null : Pick(new[] { ("", "Automatic") }.Concat(fit.Select(x => (x.id, cardName(x)))), gone ? "" : adv.gpu, v => { if (v != adv.gpu) Run(() => use(v)); }, "Graphics card"); if (pick != null) { pick.Width = 380; pick.HorizontalAlignment = HorizontalAlignment.Left; }
                return new object[] { H3("Graphics card"), pick, all.Count == 0 ? T("No NVIDIA graphics card was found.", "bad") : pick == null ? T(cardName(all[0])) : used == null || adv.gpu != "" && !gone ? null : T("In use: " + cardName(used)),
                    gone ? T("The card you chose is not in this computer now, so the engine chooses one itself.", "bad") : adv.gpu_stopped && adv.gpu != "" ? T("The engine stopped on this card. Choose another one, or Automatic.", "bad") : null,
                    pick == null ? all.Count == 0 ? null : Soft("The card that draws. With more than one NVIDIA card in the computer, you choose here which one it is.") : Soft("The card that draws. The one with the most memory is usually best. After a change the engine starts again, which takes a moment. You can't change it while pictures are being made."),
                    all.Any(x => x.old) ? Soft("Too old for this app: " + string.Join(", ", all.Where(x => x.old).Select(cardName)) + ".") : null };
            }
            Border box(params object[] inside) => new Border { Background = Brush("panel"), BorderBrush = Brush("line"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(10), Padding = new Thickness(16, 14, 16, 14), Child = Col(10, inside) };

            var rows = new StackPanel(); var count = Soft(""); var films = new StackPanel(); var filmCount = Soft("");
            async Task save(Lora x, Action change)
            {
                var before = new { x.file, x.on, x.strength, x.use, x.words }; change();
                try { adv.loras = await Api.Send<List<Lora>>("PUT", "/api/loras", new[] { new { x.file, x.on, x.strength, x.use, x.words } }); }
                catch (Problem) { x.on = before.on; x.strength = before.strength; x.use = before.use; x.words = before.words; fill(); throw; }
                fill();
            }
            void fill()
            {
                rows.Children.Clear(); films.Children.Clear(); string told(List<Lora> all, string none) => all.Count == 0 ? none : $"{all.Count(x => x.on)} of {all.Count} in use"; bool film(Lora x) => x.use == "animations";
                count.Text = told(adv.loras.Where(x => !film(x)).ToList(), "No LoRAs found yet."); filmCount.Text = told(adv.loras.Where(film).ToList(), "No LoRAs for animations found yet. Put them in the LoRAs folder, and press the refresh button at the top.");
                foreach (var y in adv.loras.Where(x => x.on || x.name.IndexOf(aFind.Trim(), StringComparison.OrdinalIgnoreCase) >= 0))
                {
                    var x = y; var tick = Tick(T(x.name, x.on ? "text" : "soft", 14, x.on), x.on, v => Run(() => save(x, () => x.on = v)), x.file); AutomationProperties.SetName(tick, "Use " + x.name);
                    object more = null;
                    if (x.on)
                    {
                        var strong = Late(N(x.strength), v => Run(async () => { double k; try { k = Read(v, "Strength", -2, 2); } catch (Problem) { fill(); throw; } await save(x, () => x.strength = k); }));
                        var use = Pick(new[] { ("all", "Everything"), ("characters", "Characters"), ("wallpapers", "Wallpapers") }, x.use, v => { if (v != x.use) Run(() => save(x, () => x.use = v)); });
                        var words = Late(x.words, v => Run(() => save(x, () => x.words = v)));
                        var power = Field("Strength", strong, "0.6 to 1 is normal. A lower number has less effect, and below 0 does the opposite. Press Enter to save");
                        more = Col(8, x.missing ? T("The file is missing. Put it back, or switch this off.", "bad", 13) : null, string.IsNullOrEmpty(x.note) ? null : Soft(x.note), film(x) ? power : Row(power, Field("Use it for", use)), Field("Trigger words", words, "Words that this LoRA needs. They are put in front of every prompt. Look on the page where you downloaded it. Press Enter to save"));
                        ((FrameworkElement)more).Margin = new Thickness(28, 0, 0, 6);
                    }
                    (film(x) ? films : rows).Children.Add(new Border { BorderBrush = Brush("line"), BorderThickness = new Thickness(0, 0, 0, 1), Padding = new Thickness(0, 7, 0, 7), Child = Col(8, tick, more) });
                }
            }
            fill();
            var again = B("\u21bb", async () => { adv = null; await detailers.Forget(); Render(); Toast("The lists are up to date."); }, "", "Look for new models, LoRAs and detector files"); AutomationProperties.SetName(again, "Refresh lists");
            var setup = B("Set up models", () => Go("setup"), "", "Get missing model files, such as the ones for animations, or add your own"); var find = Box(aFind, v => { aFind = v; fill(); }, "Search LoRAs"); find.Width = 220;
            string not = negative.text; var area = TagArea(not, 5, v => not = v); AutomationProperties.SetName(area, "Negative prompt");
            async Task keepNot(string text) { negative = await Api.Post<NegativeInfo>("/api/negative", new { text }); Render(); Toast("Saved. New pictures use this negative prompt."); }
            var page = Col(14, Join(H2("Advanced"), B("Folders", ModelFolders, "", "Open the folders for models and LoRAs, to add your own"), setup, again),
                box(H3("Model"), T(adv.use == adv.standard ? $"{Plainly(adv.standard)}, the model this app is designed for" : $"{Plainly(adv.use)}, instead of {Plainly(adv.standard)}"), adv.found ? null : T("The file of this model is missing. Press Set up models to get it, or choose another one.", "bad"), other, choose,
                    Soft("This app is designed for the WAI model: the prompts and settings are tuned for it. Other Illustrious models also work, but pictures can look different. Drafts you already have keep the model they were drawn with.")),
                box(cardRows()),
                box(new object[] { H3("CFG"), Soft("How strictly a drawing follows its prompt. Lower: softer and freer. Higher: closer to the words, but too high gives hard colours and too much contrast. New drawings use it, also when you finish or regenerate a draft.") }.Concat(Guides.Select(x => (object)Guide(adv, x.key, x.name, x.tip))).ToArray()),
                box(H3("Negative prompt"), Soft("What must not be in a picture. Every picture gets it, whatever its theme and rating, and the app never picks these tags. The basic negative prompt of the app, which starts with ai-generated, is always in front of it."), Fold("negative", "Read or change it", "The text of the negative prompt", false, area,
                    Bar(B("Save negative prompt", () => keepNot(not), "main", "New pictures use this text"), B("Standard negative prompt", async () => { if (Dialog.Sure("Put back the negative prompt that came with the app? Your text is replaced.", "Put back")) await keepNot(""); }, "", "Puts back the negative prompt that came with the app", negative.text != negative.standard)))),
                box(H3("Poses"), Soft(DefaultPoses.develop ? "Develop mode: these are the default poses. They go along with the next version, where they can't be changed or chosen." : $"The app came with {DefaultPoses.count} default poses. Those are fixed. To decide yourself, save poses of your own here and choose one in Create."), Tick("Let the app choose a pose", AutoPose, on => { AutoPose = on; Run(() => Api.Do("/api/option", new { key = "auto_pose", value = on })); }, "On: a new picture without a pose of its own gets the default pose that fits its prompt best. Off: only the words in the prompt say how they stand. A pose you choose yourself is always used"), PoseWeight(), PosePanel(poses, "Click a pose to change its name, tags or figure.", EditPose)),
                box(Join(H3("LoRAs"), find), Soft("Small add-ons that teach the model a style, a background or an object. Switch one on, and it is used for everything you make from then on. Start with one at 0.8: several at once can spoil the picture."), count, rows),
                box(H3("LoRAs for animations"), Soft("These teach AniSora a movement or an effect. They must be made for Wan 2.2 I2V 14B. Such a LoRA is often two files, one for high and one for low noise: put both in the LoRAs folder, and the app uses them together. Start with one at 0.8."), filmCount, films));
            page.MaxWidth = 780; page.HorizontalAlignment = HorizontalAlignment.Left;
            Put(null, 0, Keep(page, "advanced"), Scroll(Col(H2("About these settings"), T("You do not need anything here to make characters or wallpapers."), T("If new pictures look wrong after a change, switch your LoRAs off one by one, or go back to the WAI model."), Soft("Only LoRAs that fit are listed: for SDXL and Illustrious, and for animations those for Wan 14B. LoRAs that only make drawing faster are left out; AniSora is fast already."), Bar(HelpButton("advanced")))), 390);
        };
    }
}
