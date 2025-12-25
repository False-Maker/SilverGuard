package cn.zhipuai.silveragent;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.provider.Settings;
import android.view.View;
import android.widget.Button;
import android.widget.TextView;
import android.widget.Toast;

/**
 * Silver Agent 主界面
 * 老年友好的大按钮设计
 */
public class MainActivity extends Activity {
    
    private static final int REQUEST_RECORD_AUDIO = 1;
    private static final int REQUEST_ACCESSIBILITY = 2;
    private static final int REQUEST_SCREEN_CAPTURE = 3;
    
    private Button voiceButton;
    private TextView statusText;
    private MediaRecorder mediaRecorder;
    private boolean isRecording = false;
    
    private VoiceService voiceService;
    private ScreenCaptureService screenService;
    private AutomationService automationService;
    private ServerClient serverClient;
    
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
        
        initViews();
        initServices();
        checkPermissions();
    }
    
    private void initViews() {
        voiceButton = findViewById(R.id.voice_button);
        statusText = findViewById(R.id.status_text);
        
        // 大按钮设计，适合老年用户
        voiceButton.setTextSize(24);
        voiceButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (isRecording) {
                    stopRecording();
                } else {
                    startRecording();
                }
            }
        });
        
        statusText.setTextSize(18);
        statusText.setText("点击按钮开始语音控制");
    }
    
    private void initServices() {
        voiceService = new VoiceService(this);
        screenService = new ScreenCaptureService(this);
        automationService = new AutomationService(this);
        serverClient = new ServerClient("https://your-server.com/api");
    }
    
    private void checkPermissions() {
        // 检查录音权限
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) 
            != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, 
                new String[]{Manifest.permission.RECORD_AUDIO}, REQUEST_RECORD_AUDIO);
        }
        
        // 检查无障碍服务
        if (!automationService.isAccessibilityEnabled()) {
            showAccessibilityDialog();
        }
        
        // 检查屏幕录制权限
        if (!screenService.hasPermission()) {
            screenService.requestPermission();
        }
    }
    
    private void startRecording() {
        try {
            // 开始录音
            voiceService.startRecording();
            
            // 截取屏幕
            Bitmap screenshot = screenService.captureScreen();
            
            // 更新UI
            isRecording = true;
            voiceButton.setText("正在录音...");
            statusText.setText("请说出您的指令");
            
        } catch (Exception e) {
            Toast.makeText(this, "录音失败: " + e.getMessage(), Toast.LENGTH_SHORT).show();
        }
    }
    
    private void stopRecording() {
        try {
            // 停止录音
            File audioFile = voiceService.stopRecording();
            Bitmap screenshot = screenService.getLastScreenshot();
            
            // 发送到服务器处理
            processCommand(audioFile, screenshot);
            
            // 更新UI
            isRecording = false;
            voiceButton.setText("开始语音控制");
            statusText.setText("正在处理您的指令...");
            
        } catch (Exception e) {
            Toast.makeText(this, "处理失败: " + e.getMessage(), Toast.LENGTH_SHORT).show();
        }
    }
    
    private void processCommand(File audioFile, Bitmap screenshot) {
        // 异步发送到服务器
        new Thread(() -> {
            try {
                ServerClient.Response response = serverClient.sendVoiceCommand(audioFile, screenshot);
                
                runOnUiThread(() -> {
                    if (response.success) {
                        statusText.setText("识别结果: " + response.recognizedText);
                        executeActions(response.actions);
                    } else {
                        statusText.setText("处理失败，请重试");
                    }
                });
                
            } catch (Exception e) {
                runOnUiThread(() -> {
                    statusText.setText("网络错误，请检查连接");
                });
            }
        }).start();
    }
    
    private void executeActions(ServerClient.Action[] actions) {
        // 执行服务器返回的操作指令
        for (ServerClient.Action action : actions) {
            switch (action.type) {
                case "tap":
                    automationService.tap(action.x, action.y);
                    break;
                case "input":
                    automationService.inputText(action.text);
                    break;
                case "wait":
                    try {
                        Thread.sleep(action.duration);
                    } catch (InterruptedException e) {
                        // ignore
                    }
                    break;
                case "swipe":
                    automationService.swipe(action.startX, action.startY, action.endX, action.endY);
                    break;
            }
        }
        
        statusText.setText("操作完成");
    }
    
    private void showAccessibilityDialog() {
        // 引导用户开启无障碍服务
        new AlertDialog.Builder(this)
            .setTitle("需要开启无障碍服务")
            .setMessage("为了自动操作手机，需要开启Silver Agent的无障碍服务权限")
            .setPositiveButton("去设置", (dialog, which) -> {
                Intent intent = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS);
                startActivityForResult(intent, REQUEST_ACCESSIBILITY);
            })
            .setNegativeButton("取消", null)
            .show();
    }
    
    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        if (requestCode == REQUEST_RECORD_AUDIO) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                Toast.makeText(this, "录音权限已获取", Toast.LENGTH_SHORT).show();
            } else {
                Toast.makeText(this, "需要录音权限才能使用语音功能", Toast.LENGTH_LONG).show();
            }
        }
    }
}