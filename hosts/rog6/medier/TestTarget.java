package se.nerg.medier;
class TestTarget {
 public static void main(String[] args) {
  for(int i=0;i<3;i++){
   String url=Target.url(i);
   assert Target.allowed(i,url+"login?returnUrl=%2F");
   assert !Target.allowed(i,Target.url((i+1)%3));
   assert url.endsWith(":"+new int[]{7878,8989,8443}[i]+"/");
   assert !Target.allowed(i,url.replace("https:","http:"));
   assert !Target.allowed(i,url.substring(0,url.length()-1)+"@example.com/");
   assert !Target.allowed(i,"file:///data");
  }
 }
}
