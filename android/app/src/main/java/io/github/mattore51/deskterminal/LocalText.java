package io.github.mattore51.deskterminal;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

/** Read and close a small local text file, including on Android 7 where java.nio.file is absent. */
final class LocalText {
    static String read(InputStream source) throws IOException {
        try (InputStream in = source) {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            byte[] part = new byte[4096];
            for (int n; (n = in.read(part)) > 0; ) bytes.write(part, 0, n);
            return bytes.toString("UTF-8");
        }
    }
}
