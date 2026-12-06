package kr.property.core;

import org.json.JSONObject;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

/** CI loopback integration client. Never sends real account data. */
final class TestApi {
 static final class ApiException extends IOException {
  final int status;
  ApiException(int status,String message){super("HTTP "+status+" · "+message);this.status=status;}
 }
 static JSONObject request(String method,String path,JSONObject body,String token) throws Exception {
  if(!path.startsWith("/api/")||path.contains("\r")||path.contains("\n"))throw new IllegalArgumentException("invalid route");
  HttpURLConnection c=(HttpURLConnection)new URL("http://10.0.2.2:8089"+path).openConnection();
  c.setConnectTimeout(5000);c.setReadTimeout(5000);c.setInstanceFollowRedirects(false);
  c.setRequestMethod(method);c.setRequestProperty("Accept","application/json");
  if(token!=null&&!token.isEmpty())c.setRequestProperty("Authorization","Bearer "+token);
  try{
   if(body!=null){byte[] data=body.toString().getBytes(StandardCharsets.UTF_8);c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(data.length);try(OutputStream out=c.getOutputStream()){out.write(data);}}
   int status=c.getResponseCode();InputStream raw=status>=200&&status<300?c.getInputStream():c.getErrorStream();
   JSONObject result=new JSONObject();
   if(raw!=null)try(InputStream in=raw;ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>1048576)throw new IOException("response too large");out.write(b,0,n);}result=new JSONObject(out.toString("UTF-8"));}
   if(status<200||status>=300)throw new ApiException(status,result.optString("error","request failed"));
   return result;
  }finally{c.disconnect();}
 }
 static JSONObject credentials(String email,String password)throws Exception{return new JSONObject().put("email",email).put("password",password);}
 static String peerPath(String email)throws Exception{return "/api/messages?peer="+URLEncoder.encode(email,"UTF-8");}
}
