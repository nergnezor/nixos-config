import org.json.JSONArray;

public class TestWake {
    public static void main(String[] args) throws Exception {
        String paused = "{\"PlayState\":{\"IsPaused\":true},\"NowPlayingItem\":{}}";
        String active = paused.replace("true","false");
        assert JellyWake.state(new JSONArray("[{}]")) == -1;
        assert JellyWake.state(new JSONArray("["+paused+"]")) == 0;
        assert JellyWake.state(new JSONArray("["+paused+","+active+"]")) == 1;
        assert JellyWake.state(new JSONArray("["+active+","+paused+"]")) == 1;
        System.out.println("idle / paused / playing OK");
    }
}
