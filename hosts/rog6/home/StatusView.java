package se.nerg.roghem;

import android.content.Context;
import android.webkit.*;
import java.io.*;
import java.net.*;
import java.util.*;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** Local, read-only rendering of the same status.html that Medier uses. */
public final class StatusView extends WebView {
    private static final String ORIGIN = "https://rog-home.invalid";
    private static final List<String> PATHS = Arrays.asList(
        "/", "/recent", "/activity", "/data/900", "/data/3600", "/data/21600", "/data/86400");
    public StatusView(Context context, byte[] key) {
        super(context);
        if (key.length != 32) throw new IllegalArgumentException();
        final SecretKeySpec secret = new SecretKeySpec(key, "HmacSHA256");
        getSettings().setAllowFileAccess(false);
        getSettings().setAllowContentAccess(false);
        getSettings().setJavaScriptEnabled(true);
        setBackgroundColor(0xff000000);
        setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) { return true; }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {
                String url = req.getUrl().toString();
                int index = url.startsWith(ORIGIN + "/") ? PATHS.indexOf(url.substring(ORIGIN.length())) : -1;
                Map<String,String> headers = new HashMap<>();
                headers.put("Cache-Control", "no-store");
                headers.put("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'");
                if (index >= 0 && "GET".equals(req.getMethod())) {
                    try {
                        byte[] bytes = read(secret, (byte)(4 + index));
                        return new WebResourceResponse(index == 0 ? "text/html" : "application/json",
                            "utf-8", 200, "OK", headers, new ByteArrayInputStream(bytes));
                    } catch (Exception unavailable) {
                        if (index == 0) v.postDelayed(() -> { if (v.isAttachedToWindow()) v.reload(); }, 5000);
                    }
                }
                return new WebResourceResponse("text/plain", "utf-8", 503, "Unavailable",
                    headers, new ByteArrayInputStream(new byte[0]));
            }
        });
        loadUrl(ORIGIN + "/");
    }

    private static byte[] read(SecretKeySpec secret, byte code) throws Exception {
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1",18464), 1500);
            socket.setSoTimeout(12000);
            DataInputStream input = new DataInputStream(socket.getInputStream());
            byte[] nonce = new byte[32];
            input.readFully(nonce);
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secret);
            mac.update(nonce);
            mac.update(code);
            OutputStream out = socket.getOutputStream();
            out.write(code);
            out.write(mac.doFinal());
            out.flush();
            ByteArrayOutputStream data = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (data.size() + n > 2097152) throw new IOException();
                data.write(buffer,0,n);
            }
            if (data.size()==0) throw new EOFException();
            return data.toByteArray();
        }
    }
}
