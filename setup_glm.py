import os

env_path = '.env'
new_lines = []
updated_keys = set()

# Official AutoGLM-Phone cloud API configuration with user's API key
glm_config = {
    "OPENAI_BASE_URL": "https://open.bigmodel.cn/api/paas/v4",
    "AGENT_BASE_URL": "https://open.bigmodel.cn/api/paas/v4",
    "MODEL_NAME": "autoglm-phone",
    "OPENAI_API_KEY": "c5fb111a32354f50bacde7f5f5fa1cad.tGtZcvMLcMHl1g2G",
    "PHONE_AGENT_API_KEY": "c5fb111a32354f50bacde7f5f5fa1cad.tGtZcvMLcMHl1g2G",
}

if os.path.exists(env_path):
    with open(env_path, 'r', encoding='utf-8') as f:
        for line in f:
            if '=' in line:
                key = line.split('=')[0].strip()
                if key in glm_config:
                    new_lines.append(f"{key}={glm_config[key]}\n")
                    updated_keys.add(key)
                else:
                    new_lines.append(line)
            else:
                new_lines.append(line)

# Add missing keys
for key, val in glm_config.items():
    if key not in updated_keys:
        new_lines.append(f"{key}={val}\n")

with open(env_path, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("✅ AutoGLM-Phone 配置完成!")
print("   Model: autoglm-phone")
print("   API Key: 已配置")
print("\n现在可以运行: python main.py --voice")
