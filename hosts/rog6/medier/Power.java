package se.nerg.medier;

final class Power {
    static String label(double microamps) {
        if (!Double.isFinite(microamps)) return "Batterinetto  –";
        if (microamps == 0) return "Batterinetto  0 mA · 0 W";
        String direction = microamps < 0 ? "Ut ur batteriet" : "Till batteriet";
        double ma = Math.abs(microamps) / 1000;
        return String.format("%s  %.0f mA · ≈ %.2f W", direction, ma, ma * 8 / 1000);
    }
}
