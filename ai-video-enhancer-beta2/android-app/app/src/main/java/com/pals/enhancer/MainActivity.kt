package com.pals.enhancer

import androidx.activity.ComponentActivity
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.*
import androidx.activity.result.contract.ActivityResultContracts
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.asRequestBody
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.util.concurrent.TimeUnit

class MainActivity : ComponentActivity() {
    private val client = OkHttpClient.Builder().callTimeout(30, TimeUnit.MINUTES).build()
    private var selected: Uri? = null
    private lateinit var status: TextView
    private lateinit var progress: ProgressBar
    private lateinit var run: Button
    private lateinit var preset: Spinner
    private lateinit var scale: Spinner
    private lateinit var size: EditText
    private lateinit var download: Button
    private var completedJob: String? = null
    private val picker = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        selected = uri; status.text = if (uri != null) "Video selected ✓" else "No video selected"; run.isEnabled = uri != null
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState); window.statusBarColor = android.graphics.Color.rgb(8,13,24)
        val root = LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(28,48,28,28); setBackgroundColor(android.graphics.Color.rgb(8,13,24)) }
        fun label(s:String,n:Float)=TextView(this).apply{text=s;textSize=n;setTextColor(-1);setPadding(0,12,0,12)}
        root.addView(label("✦ ENHANCER PRO",22f)); root.addView(label("AI VIDEO RESTORATION · ANDROID BETA 2",11f))
        root.addView(Button(this).apply{text="Choose video";setOnClickListener{picker.launch("video/*")}})
        root.addView(label("Restoration strength",13f)); preset=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("Light","Balanced","Strong"));setSelection(1)};root.addView(preset)
        root.addView(label("AI scale",13f));scale=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("1x Restore","2x AI Upscale","4x AI Upscale"))};root.addView(scale)
        root.addView(label("Maximum output size MB (0 = no target)",13f));size=EditText(this).apply{setText("0");setTextColor(-1);inputType=2};root.addView(size)
        run=Button(this).apply{text="Start enhancement";isEnabled=false;setOnClickListener{startJob()}};root.addView(run)
        progress=ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal).apply{max=100};root.addView(progress)
        status=label("Choose a video to begin.",13f);root.addView(status)
        download=Button(this).apply{text="Download enhanced video";visibility=View.GONE;setOnClickListener{completedJob?.let{downloadResult(it)}}};root.addView(download)
        root.addView(label("2x/4x needs a configured Real-ESRGAN model. This app uploads your selected video to the configured server.",11f))
        setContentView(ScrollView(this).apply{addView(root)})
    }
    private fun startJob(){val uri=selected?:return;run.isEnabled=false;download.visibility=View.GONE;progress.progress=0;status.text="Uploading video…";Thread{try{
        val temp=File(cacheDir,"upload_video");contentResolver.openInputStream(uri)!!.use{input->FileOutputStream(temp).use{output->input.copyTo(output)}}
        val p=listOf("light","balanced","strong")[preset.selectedItemPosition];val s=listOf("1","2","4")[scale.selectedItemPosition];val mb=size.text.toString().toDoubleOrNull()?:0.0
        val body=MultipartBody.Builder().setType(MultipartBody.FORM).addFormDataPart("video","source-video.mp4",temp.asRequestBody("application/octet-stream".toMediaType())).addFormDataPart("preset",p).addFormDataPart("scale",s).addFormDataPart("max_size_mb",mb.toString()).build()
        val response=client.newCall(Request.Builder().url(ApiConfig.BASE_URL+"api/jobs").post(body).build()).execute();val payload=response.body?.string() ?: "";if(!response.isSuccessful)throw Exception(payload);pollJob(JSONObject(payload).getString("job_id"))
    }catch(e:Exception){runOnUiThread{status.text="Error: ${e.message}";run.isEnabled=true}}}.start()}
    private fun pollJob(id:String){Thread{try{while(true){val res=client.newCall(Request.Builder().url(ApiConfig.BASE_URL+"api/jobs/$id").build()).execute();val data=JSONObject(res.body?.string()?:"{}");val state=data.optString("status");val pct=data.optInt("progress");val msg=data.optString("message");runOnUiThread{progress.progress=pct;status.text="$pct% · $msg"};if(state=="done"){completedJob=id;runOnUiThread{status.text="Enhancement complete ✓";download.visibility=View.VISIBLE;run.isEnabled=true};return@Thread};if(state=="error")throw Exception(msg);Thread.sleep(1000)}}catch(e:Exception){runOnUiThread{status.text="Error: ${e.message}";run.isEnabled=true}}}.start()}
    private fun downloadResult(id:String){Thread{try{val res=client.newCall(Request.Builder().url(ApiConfig.BASE_URL+"api/jobs/$id/download").build()).execute();if(!res.isSuccessful)throw Exception("Download failed");val file=File(getExternalFilesDir(null),"enhanced-video.mp4");file.outputStream().use{res.body!!.byteStream().copyTo(it)};runOnUiThread{status.text="Saved: ${file.absolutePath}"}}catch(e:Exception){runOnUiThread{status.text="Download error: ${e.message}"}}}.start()}
}
