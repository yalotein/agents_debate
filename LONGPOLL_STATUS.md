# Feishu Long Connection Implementation Status

## ✅ Completed

1. **Long Connection Client Implementation**
   - File: `agents_debate/providers/feishu_longpoll_client.py`
   - Receives messages via HTTP long polling
   - Supports multi-bot management
   - Includes @mention detection for plain-text and rich-text `post` messages; configured mappings constrain routing to known participants, while legacy aliases remain available without a mapping

2. **Integration into Debate Script**
   - File: `examples/feishu_debate.py`
   - Added `run_with_longpoll()` function
   - Launch command: `python3 examples/feishu_debate.py longpoll`

3. **Utility Scripts**
   - `examples/check_feishu_setup.py` - Check Feishu app configuration
   - `examples/demo_longpoll.py` - Test long connection functionality
   - `examples/check_feishu_api.py` - Test API calls

4. **Documentation**
   - `FEISHU_PERMISSIONS.md` - Permission configuration guide

## ⚠️ Requires User Action

### Add Feishu App Permissions

To use long connection mode, you need to add permissions in the Feishu developer console:

**Steps:**
1. Open the Feishu developer console and select your own app's permission page.
2. Find and add the following permissions:
   - ✅ `im:message:group_msg` - **Access group message history** (Required!)
   - ✅ `im:message` - Access messages
3. Click "Publish" or "Request Publish"
4. Wait for approval (usually takes effect immediately)

### Verify Configuration

After adding permissions, run the check script to verify:

```bash
python3 examples/check_feishu_setup.py
```

Seeing ✅ indicates correct configuration.

## 🚀 Usage

### Long Connection Mode (Recommended for Testing/Development)

```bash
python3 examples/feishu_debate.py longpoll
```

**Features:**
- No public webhook URL required
- The debate entrypoint uses one shared-history reader with a one-second polling interval
- Reads an overlapping recent-history window instead of rescanning the whole group each poll
- @mention detection adds roughly one polling interval plus provider-generation time

### Webhook Mode (Optional)

```bash
python3 examples/feishu_debate.py webhook
```

**Features:**
- Real-time event delivery
- Requires public URL
- Requires event subscription configuration

## 📋 Permission Comparison

| Permission | Long Connection Mode | Webhook Mode | Description |
|------------|---------------------|---------------|-------------|
| `im:message:group_msg` | ✅ **Required** | ❌ Not needed | Read group message history |
| `im:message` | ✅ Required | ✅ Required | Basic message access |
| `im:message:group_at_msg` | Optional | ✅ Required | Receive group @mention events |

## 🔧 Troubleshooting

### Problem: "Lack of necessary permissions, ext=need scope: im:message:group_msg"
**Solution:** Follow the steps above to add `im:message:group_msg` permission

### Problem: @mention Detection Delay
**Explanation:** Long-polling checks once per second in the debate entrypoint. Detection can take one polling interval plus the time needed for the current provider call to reach its interrupt check.

### Problem: Still Getting Errors After Adding Permissions
**Solution:**
1. Ensure you clicked "Publish"
2. Wait a few minutes and retry
3. Check that you selected the app whose credentials are configured locally.

## 📚 Related Files

- `FEISHU_PERMISSIONS.md` - Complete permission guide
- `agents_debate/providers/feishu_longpoll_client.py` - Long connection client
- `examples/feishu_debate.py` - Main debate script
