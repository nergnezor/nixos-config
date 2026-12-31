package se.nerg.medier;

final class Target {
    static String url(int tab) {
        return "https://rog6-media.taild0217.ts.net:" + new int[]{7878,8989,8443}[tab] + "/";
    }

    static boolean allowed(int tab, String link) {
        return link.startsWith(url(tab));
    }
}
