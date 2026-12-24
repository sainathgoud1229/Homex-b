"""Independent MediaPipe runtime check and local-only webcam timing."""

import sys, time, json, csv, hashlib, tempfile, resource, secrets, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np, onnxruntime as ort

sys.path.insert(0, str(Path.cwd()))
from src.vision.multi_person_pipeline import MultiPersonPosePipeline

cv2.setNumThreads(2)
clock = time.perf_counter


def ms(t):
    return (clock() - t) * 1000


def check(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected file " + str(path))
    return path


class Runtime:
    def __init__(self, model):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.net = ort.InferenceSession(
            str(model.model_path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        self.names = list(model.model.getUnconnectedOutLayersNames())
        self.key = self.net.get_inputs()[0].name

    def getUnconnectedOutLayersNames(self):
        return self.names

    def setInput(self, x):
        self.x = np.ascontiguousarray(x)

    def forward(self, names):
        return self.net.run(names, {self.key: self.x})


def timed(model, store, key):
    original = model.infer

    def f(*args, **kwargs):
        t = clock()
        try:
            return original(*args, **kwargs)
        finally:
            store[key] += ms(t)

    model.infer = f


class Runner:
    def __init__(self, paths, mode):
        self.pipe = MultiPersonPosePipeline(*paths)
        self.times = {}
        for m, key in [
            (self.pipe.person_detector, "detect"),
            (self.pipe.pose_estimator, "pose"),
        ]:
            if mode == "ORT":
                m.model = Runtime(m)
            timed(m, self.times, key)

    def run(self, im, reset):
        if reset:
            self.pipe.person_tracker.reset()
        self.times.update(detect=0.0, pose=0.0)
        t = clock()
        _, p, s = self.pipe.process_frame(im)
        return p, dict(
            pipeline=ms(t),
            **self.times,
            poses=int(s["successful_poses"]),
            detections=int(s["detected_persons"]),
            pose_errors=sum(bool(x.get("error")) for x in p),
        )


def pilot(root):
    check(
        root / "benchmark.py",
        "1c775483e23f3dcbf20f74221c2035c4ea311c7264b4f775927fb91bd8c96562",
    )
    sys.path.insert(0, str(root))
    from benchmark import match, measure

    pilot = json.loads(
        check(
            root / "pilot.json",
            "8ba1130513241425f5d5e195072433ef399abcd936b3777a8bbea8351429053d",
        ).read_text()
    )
    samples = []
    for s in pilot["samples"]:
        name = s["image"]["file_name"]
        im = cv2.imread(
            str(check(root / "pics" / name, hashes["images"][name])),
            cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION,
        )
        samples.append((im, s))
    for runner in runs.values():
        for im, _ in samples[:3]:
            runner.run(im, True)
    records = []
    for idx, (im, s) in enumerate(samples):
        for mode in ["OpenCV", "ORT"] if idx % 2 == 0 else ["ORT", "OpenCV"]:
            people, result = runs[mode].run(im, True)
            pairs = match(s["people"], [p for p in people if p["pose_available"]])
            scores = [
                v
                for i, g in enumerate(s["people"])
                for v in measure(g, pairs.get(i), pilot["joints"])
                if v[1] == 2
            ]
            records.append(
                dict(
                    mode=mode,
                    image=s["image"]["id"],
                    matches=len(pairs),
                    hits=sum(int(v[4]) for v in scores),
                    visible=len(scores),
                    **result,
                )
            )
        if idx % 12 == 11:
            print(idx + 1, "of 48 paired images", flush=True)
    dest = Path(tempfile.mkdtemp(dir=root, prefix="runtime563-"))
    with (dest / "paired.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print("Results", dest)
    for mode in runs:
        rows = [r for r in records if r["mode"] == mode]
        data = {
            k: sum(r[k] for r in rows)
            for k in (
                "detections",
                "poses",
                "matches",
                "hits",
                "visible",
                "pose_errors",
            )
        }
        data["PCK"] = round(100 * data["hits"] / data["visible"], 2)
        data["median_ms"] = round(float(np.median([r["pipeline"] for r in rows])), 2)
        data["p95_ms"] = round(
            float(np.percentile([r["pipeline"] for r in rows], 95)), 2
        )
        print(mode, data)
        if mode == "OpenCV" and [
            data[k] for k in ("detections", "poses", "matches", "hits", "visible")
        ] != [44, 41, 37, 377, 1178]:
            raise SystemExit("Baseline mismatch. Check files before proceeding.")
    changed = sum(
        any(x[k] != y[k] for k in ["poses", "matches", "hits", "detections"])
        for x, y in zip(records[::2], records[1::2])
    )
    print("Images with changed counts:", changed, "/ 48. Timing excludes transport.")
    return changed


root = Path(sys.argv[1]).resolve()
hashes = json.loads(
    check(
        root / "checksums.json",
        "18521cb495425efa6dcc6b1dbdaf77f750961b680a9da6ec48f45870adb9aaa2",
    ).read_text()
)
paths = [str(check(Path("models") / k, v)) for k, v in sorted(hashes["models"].items())]
runs = {m: Runner(paths, m) for m in ["OpenCV", "ORT"]}
if "--skip-pilot" not in sys.argv:
    pilot(root)
if "--pilot-only" in sys.argv:
    sys.exit(0)

host = "127.0.0.1:8767"
token = secrets.token_hex(24)
lock = threading.Lock()


class API(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 12

    def log_message(self, *args):
        pass

    def send(self, obj, code=200, html=False):
        body = (obj if html else json.dumps(obj)).encode()
        self.send_response(code)
        self.send_header(
            "Content-Type", "text/html; charset=utf-8" if html else "application/json"
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(body)))
        if code >= 400:
            self.close_connection = True
            self.send_header("Connection", "close")
        if getattr(self,'joined',False) and code==200:
            # buffer headers followed by the JSON body in one socket write
            self._headers_buffer.extend([b"\r\n",body])
            self.flush_headers()
        else:
            self.end_headers()
            self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != host or self.path != "/":
            return self.send({}, 404)
        return self.send(
            Path(__file__)
            .with_name("index.html")
            .read_text(encoding="utf8")
            .replace("TOKEN_HERE", token),
            html=True,
        )

    def do_POST(self):
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin") != "http://" + host
            or self.headers.get("X-Test") != token
            or self.path != "/frame"
        ):
            return self.send({"error": "unauthorized"}, 403)
        mode = self.headers.get("X-Mode")
        stage = "request"
        try:
            start = clock()
            n = int(self.headers["Content-Length"])
            if not 0 < n <= 2000000 or mode not in runs:
                return self.send({"error": "invalid_request"}, 400)
            data = self.rfile.read(n)
            self.joined = self.headers.get("X-Write") == "joined"
            if self.headers.get("X-Synthetic") == "yes":
                time.sleep(.06)
                return self.send({"server_ms": ms(start), "bytes":len(data),"padding":"x"*128})
            stage = "decode"
            frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if frame is None or max(frame.shape) > 960:
                return self.send({"error": "bad_jpeg"}, 400)
            decode = ms(start)
            stage = "inference"
            with lock:
                _, result = runs[mode].run(frame, self.headers.get("X-Reset") == "yes")
            result.update(
                decode=decode,
                cpu=time.process_time(),
                rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            )
        except Exception as exc:
            return self.send({"error": stage + "_" + type(exc).__name__}, 500)
        self.send(result)


print("Open http://" + host + " in Windows Chrome or Edge. Ctrl+C to exit.", flush=True)
try:
    ThreadingHTTPServer(("127.0.0.1", 8767), API).serve_forever()
except KeyboardInterrupt:
    pass
