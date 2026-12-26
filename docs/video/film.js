// film.js: films index.html frame by frame with headless Chrome.
//   node film.js still B 12.3 out.jpg         one frame (scene, second) as a JPEG
//   node film.js scene B out.mp4              a whole scene at 30 fps, encoded once by ffmpeg
// Needs: npm i puppeteer-core, a Chrome (CHROME=/path/to/chrome, default /usr/bin/google-chrome), ffmpeg, and the Inter font.
// The three scenes are joined with ffmpeg's concat demuxer and -c copy.
const puppeteer = require("puppeteer-core"), { spawn } = require("child_process"), fs = require("fs"), path = require("path");
const FPS = 30, PAGE = "file://" + path.join(__dirname, "index.html");
(async () => {
  const [mode, scene, a, b] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", headless: "new",
    args: ["--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", "--font-render-hinting=none", "--force-color-profile=srgb"] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
  await page.goto(PAGE); await page.evaluate(() => window.ready());
  const shot = async t => { await page.evaluate((s, t) => window.show(s, t), scene, t); return page.screenshot({ type: "jpeg", quality: 92 }); };
  if (mode === "still") { fs.writeFileSync(b, await shot(+a)); }
  else {
    const dur = await page.evaluate(s => window.DUR[s], scene), n = Math.round(dur * FPS), tmp = a.replace(/\.mp4$/, ".part.mp4");
    const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-",
      "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", String(FPS), "-movflags", "+faststart", tmp], { stdio: ["pipe", "inherit", "inherit"] });
    const done = new Promise((res, rej) => ff.on("exit", c => c === 0 ? res() : rej(new Error("ffmpeg " + c))));
    for (let i = 0; i < n; i++) { const buf = await shot(i / FPS); if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once("drain", r)); }
    ff.stdin.end(); await done; fs.renameSync(tmp, a); console.log(scene, n, "frames ->", a);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
