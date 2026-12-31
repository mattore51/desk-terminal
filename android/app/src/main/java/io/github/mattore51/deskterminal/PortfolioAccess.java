package io.github.mattore51.deskterminal;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.UUID;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

import org.json.JSONObject;

/** One authenticated encrypted record, outside the WebView, export and portfolio database. */
final class PortfolioAccess {
    private static final String ALIAS = "DeskPortfolioRead";
    private static final String STORE = "AndroidKeyStore";
    private static final String CIPHER = "AES/GCM/NoPadding";
    final String repo, token, id;

    PortfolioAccess(String repo, String token) {
        this(repo, token, UUID.randomUUID().toString());
    }

    private PortfolioAccess(String repo, String token, String id) {
        this.repo = repo;
        this.token = token;
        this.id = id;
    }

    static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences("private-portfolio", Context.MODE_PRIVATE);
    }

    private static SecretKey key(boolean create) throws Exception {
        KeyStore store = KeyStore.getInstance(STORE);
        store.load(null);
        if (!create || store.containsAlias(ALIAS)) return (SecretKey) store.getKey(ALIAS, null);
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE);
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }

    void save(Context context) throws Exception {
        Cipher cipher = Cipher.getInstance(CIPHER);
        cipher.init(Cipher.ENCRYPT_MODE, key(true));
        byte[] clear = new JSONObject().put("repo", repo).put("token", token).put("id", id)
                .toString().getBytes(StandardCharsets.UTF_8);
        byte[] encrypted = cipher.doFinal(clear);
        if (!prefs(context).edit().putString("iv", Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP))
                .putString("record", Base64.encodeToString(encrypted, Base64.NO_WRAP)).commit())
            throw new java.io.IOException();
    }

    static PortfolioAccess read(Context context) throws Exception {
        SharedPreferences p = prefs(context);
        Cipher cipher = Cipher.getInstance(CIPHER);
        cipher.init(Cipher.DECRYPT_MODE, key(false),
                new GCMParameterSpec(128, Base64.decode(p.getString("iv", ""), Base64.NO_WRAP)));
        byte[] clear = cipher.doFinal(Base64.decode(p.getString("record", ""), Base64.NO_WRAP));
        JSONObject data = new JSONObject(new String(clear, StandardCharsets.UTF_8));
        return new PortfolioAccess(data.getString("repo"), data.getString("token"), data.getString("id"));
    }

    static void forget(Context context) throws Exception {
        if (!prefs(context).edit().clear().commit()) throw new java.io.IOException();
        KeyStore store = KeyStore.getInstance(STORE);
        store.load(null);
        store.deleteEntry(ALIAS);
    }
}
