# Feishu App Permissions Guide

This guide explains the required permissions for different integration modes with Feishu (Lark).

## Integration Modes

### Mode 1: Webhook (Recommended for Production)

**Required Permissions:**
- `im:message` - Receive message events
- `im:message:group_at_msg` - Receive group @mention events
- `contact:user.base:readonly` - Read user information (optional, for better @mention handling)

**Setup:**
1. Configure event subscription in Feishu developer console
2. Set up webhook URL to receive events
3. Encrypt key and verification token are recommended

**Advantages:**
- Real-time event delivery
- No polling overhead
- Lower API usage

### Mode 2: Long Polling (For Testing/Development)

**Required Permissions:**
- `im:message:group_msg` - ⚠️ **Critical** - Read message history from groups
- `im:message` - Basic message access
- `contact:user.base:readonly` - Read user information (optional)

**Setup:**
1. Add the `im:message:group_msg` permission to your Feishu app
2. No public URL needed
3. Client polls for new messages every 3 seconds

**Advantages:**
- No need for public webhook URL
- Easier for local development

**Disadvantages:**
- Higher API usage (polling every 3 seconds)
- 3-second delay for @mention detection
- Requires additional permission

## How to Add Permissions

### Step 1: Go to Feishu Developer Console

Navigate to: https://open.feishu.cn/app

### Step 2: Select Your App

Choose the app you want to configure (e.g., `cli_aae370da8bf89d06`)

### Step 3: Go to Permissions

Click "权限管理" (Permission Management) or navigate to:
`https://open.feishu.cn/app/{APP_ID}/app/config/permission`

### Step 4: Add Required Permissions

Find and enable the following permissions:

#### For Webhook Mode:
- ✅ `im:message` - 接收消息
- ✅ `im:message:group_at_msg` - 接收群组@消息

#### For Long Polling Mode:
- ✅ `im:message:group_msg` - **获取群组消息历史** (Required for polling!)
- ✅ `im:message` - 获取消息
- ✅ `contact:user.base:readonly` - 获取用户基本信息 (Optional)

### Step 5: Publish and Test

1. Click "发布" (Publish) or "申请发布" (Request Publish)
2. Wait for approval (usually instant for development apps)
3. Restart your application

## Troubleshooting

### Error: "Lack of necessary permissions, ext=need scope: im:message:group_msg"

**Solution:** Add the `im:message:group_msg` permission following the steps above.

### Error: "field validation failed"

**Solution:** Check that your `container_id_type` parameter is set to `"chat"` in API calls.

### @Mentions Not Detected

**For Webhook:** Check that event subscription is properly configured.

**For Long Polling:** 
1. Verify `im:message:group_msg` permission is enabled
2. Check that the bot has permission to read messages in the group
3. Ensure the bot is added to the group

## Permission Comparison Table

| Permission | Webhook | Long Poll | Description |
|------------|---------|-----------|-------------|
| `im:message` | ✅ Required | ✅ Required | Basic message access |
| `im:message:group_at_msg` | ✅ Required | Optional | Receive @mention events |
| `im:message:group_msg` | Optional | ✅ **Required** | Read group message history |
| `contact:user.base:readonly` | Optional | Optional | Get user info for @mentions |

## Quick Setup Checklist

### For Webhook Mode:
- [ ] Add `im:message` permission
- [ ] Add `im:message:group_at_msg` permission
- [ ] Configure event subscription in Feishu console
- [ ] Set encrypt_key and verification_token
- [ ] Deploy webhook server to public URL

### For Long Polling Mode:
- [ ] Add `im:message:group_msg` permission
- [ ] Add `im:message` permission
- [ ] Set `FEISHU_GROUP_CHAT_ID` in .env
- [ ] Test with `python3 agents_debate/examples/test_longpoll.py`

## Need Help?

- Feishu Developer Docs: https://open.feishu.cn/document
- API Troubleshooting: Check the `log_id` in error responses at https://open.feishu.cn/search
