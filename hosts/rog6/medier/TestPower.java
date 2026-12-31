package se.nerg.medier;

import java.util.Locale;

class TestPower {
    public static void main(String[] args) {
        Locale.setDefault(Locale.forLanguageTag("sv-SE"));
        assert Power.label(-125000).equals("Ut ur batteriet  125 mA · ≈ 1,00 W");
        assert Power.label(250000).equals("Till batteriet  250 mA · ≈ 2,00 W");
        assert Power.label(0).equals("Batterinetto  0 mA · 0 W");
        assert Power.label(Double.NaN).equals("Batterinetto  –");
    }
}
