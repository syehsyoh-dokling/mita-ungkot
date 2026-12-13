package org.muwahid.mitaungkot;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.os.StatFs;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.mediapipe.tasks.genai.llminference.LlmInference;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * The phone's own language model: reports what the phone can carry, downloads a model file once (checked against its
 * SHA-256), and writes short answers offline. It never decides whether to sail; the app's engine does that.
 */
@CapacitorPlugin(name = "LocalModel")
public class LocalModelPlugin extends Plugin {

    private final Map<String, LlmInference> loaded = new HashMap<>();
    private final Set<String> downloading = new HashSet<>(); // one download per file at a time
    private volatile boolean busy = false;

    private File dir() {
        File d = new File(getContext().getFilesDir(), "models");
        if (!d.exists()) d.mkdirs();
        return d;
    }

    private static boolean safeName(String name) {
        return name != null && name.matches("[A-Za-z0-9._-]{1,120}") && !name.contains("..");
    }

    @PluginMethod
    public void device(PluginCall call) {
        ActivityManager am = (ActivityManager) getContext().getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mem = new ActivityManager.MemoryInfo();
        am.getMemoryInfo(mem);
        StatFs fs = new StatFs(getContext().getFilesDir().getAbsolutePath());
        JSArray abis = new JSArray();
        for (String abi : Build.SUPPORTED_ABIS) abis.put(abi);
        JSObject out = new JSObject();
        out.put("ramMb", mem.totalMem / (1024 * 1024));
        out.put("freeRamMb", mem.availMem / (1024 * 1024));
        out.put("freeStorageMb", fs.getAvailableBytes() / (1024 * 1024));
        out.put("sdk", Build.VERSION.SDK_INT);
        out.put("android", Build.VERSION.RELEASE);
        out.put("abis", abis);
        out.put("cores", Runtime.getRuntime().availableProcessors());
        out.put("model", Build.MANUFACTURER + " " + Build.MODEL);
        call.resolve(out);
    }

    @PluginMethod
    public void installed(PluginCall call) {
        JSArray files = new JSArray();
        File[] list = dir().listFiles();
        if (list != null) {
            for (File f : list) {
                if (f.getName().endsWith(".part")) continue;
                JSObject o = new JSObject();
                o.put("name", f.getName());
                o.put("bytes", f.length());
                files.put(o);
            }
        }
        JSObject out = new JSObject();
        out.put("files", files);
        call.resolve(out);
    }

    @PluginMethod
    public void download(PluginCall call) {
        String url = call.getString("url");
        String name = call.getString("name");
        String sha = call.getString("sha256", "");
        if (url == null || !url.startsWith("https://") || !safeName(name)) {
            call.reject("bad request");
            return;
        }
        synchronized (downloading) {
            if (!downloading.add(name)) {
                call.reject("busy");
                return;
            }
        }
        call.setKeepAlive(true);
        new Thread(() -> {
            File part = new File(dir(), name + ".part");
            File done = new File(dir(), name);
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                c.setInstanceFollowRedirects(true);
                c.setConnectTimeout(20000);
                c.setReadTimeout(60000);
                long total = c.getContentLengthLong();
                MessageDigest md = MessageDigest.getInstance("SHA-256");
                long got = 0, lastSent = 0;
                try (InputStream in = c.getInputStream(); FileOutputStream out = new FileOutputStream(part)) {
                    byte[] buf = new byte[1 << 16];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                        md.update(buf, 0, n);
                        got += n;
                        if (got - lastSent > (4 << 20)) {
                            lastSent = got;
                            JSObject p = new JSObject();
                            p.put("name", name);
                            p.put("done", got);
                            p.put("total", total);
                            notifyListeners("progress", p);
                        }
                    }
                }
                StringBuilder hex = new StringBuilder();
                for (byte b : md.digest()) hex.append(String.format("%02x", b));
                if (!sha.isEmpty() && !sha.equalsIgnoreCase(hex.toString())) {
                    part.delete();
                    call.reject("checksum");
                    return;
                }
                if (done.exists()) done.delete();
                if (!part.renameTo(done)) throw new Exception("rename");
                JSObject ok = new JSObject();
                ok.put("name", name);
                ok.put("bytes", done.length());
                call.resolve(ok);
            } catch (Exception e) {
                part.delete();
                call.reject(e.getMessage() == null ? "download" : e.getMessage());
            } finally {
                synchronized (downloading) {
                    downloading.remove(name);
                }
                call.setKeepAlive(false);
            }
        }).start();
    }

    @PluginMethod
    public void remove(PluginCall call) {
        String name = call.getString("name");
        if (!safeName(name)) {
            call.reject("bad request");
            return;
        }
        LlmInference llm = loaded.remove(name);
        if (llm != null) llm.close();
        new File(dir(), name).delete();
        call.resolve();
    }

    @PluginMethod
    public void generate(PluginCall call) {
        String name = call.getString("name");
        String prompt = call.getString("prompt", "");
        int maxTokens = call.getInt("maxTokens", 1024);
        File file = safeName(name) ? new File(dir(), name) : null;
        if (file == null || !file.exists()) {
            call.reject("model missing");
            return;
        }
        if (busy) {
            call.reject("busy");
            return;
        }
        busy = true;
        new Thread(() -> {
            try {
                LlmInference llm = loaded.get(name);
                if (llm == null) {
                    for (LlmInference other : loaded.values()) other.close();
                    loaded.clear();
                    LlmInference.LlmInferenceOptions options = LlmInference.LlmInferenceOptions.builder()
                        .setModelPath(file.getAbsolutePath())
                        .setMaxTokens(maxTokens)
                        .build();
                    llm = LlmInference.createFromOptions(getContext(), options);
                    loaded.put(name, llm);
                }
                long t0 = System.currentTimeMillis();
                String text = llm.generateResponse(prompt);
                JSObject out = new JSObject();
                out.put("text", text);
                out.put("ms", System.currentTimeMillis() - t0);
                call.resolve(out);
            } catch (Throwable e) {
                call.reject(e.getMessage() == null ? "generate" : e.getMessage());
            } finally {
                busy = false;
            }
        }).start();
    }
}
