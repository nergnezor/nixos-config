package se.nerg.roghem;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.DataInputStream;
import java.net.Socket;
import java.net.InetSocketAddress;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.json.JSONObject;

final class Stats {
    static JSONObject read(String key, int range) throws Exception {
        if (key == null) throw new IOException("Missing key");
        byte[] secret = new byte[32];
        for (int i = 0; i < secret.length; i++) {
            secret[i] = (byte)Integer.parseInt(key.substring(i*2, i*2+2), 16);
        }
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", 18464), 1500);
            socket.setSoTimeout(7500);
            byte[] nonce = new byte[32];
            new DataInputStream(socket.getInputStream()).readFully(nonce);
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            mac.update(nonce);
            mac.update((byte)range);
            socket.getOutputStream().write(range);
            socket.getOutputStream().write(mac.doFinal());
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            InputStream in = socket.getInputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) != -1) {
                if (bytes.size() + n > 128 * 1024) throw new IOException("Oversized response");
                bytes.write(buf, 0, n);
            }
            return new JSONObject(bytes.toString("UTF-8"));
        }
    }
}
