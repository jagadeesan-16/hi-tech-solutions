/**
 * HI-Tech-IT-Solutions — Free Email Notification Webhook (Google Apps Script)
 *
 * Security:
 * - Store a strong random secret in Project Settings -> Script Properties:
 *     Key:   WEBHOOK_SECRET
 *     Value: (generate 32+ random characters; match GOOGLE_SCRIPT_WEBHOOK_SECRET on Render)
 * - Never hardcode secrets inside this file.
 * - Deploy as Web App: Execute as "Me", Who has access "Anyone".
 */

var MAX_SUBJECT_LENGTH = 180;
var MAX_BODY_LENGTH = 40000;
var EMAIL_REGEX = /^[^\s@<>()[\]\\,;:"\r\n]+@[^\s@<>()[\]\\,;:"\r\n]+\.[^\s@<>()[\]\\,;:"\r\n]+$/;

function constantTimeEquals_(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  var len = Math.max(a.length, b.length);
  var diff = a.length ^ b.length;
  for (var i = 0; i < len; i++) {
    var ca = i < a.length ? a.charCodeAt(i) : 0;
    var cb = i < b.length ? b.charCodeAt(i) : 0;
    diff |= ca ^ cb;
  }
  return diff === 0;
}

function stripHeaderControls_(value, maxLen) {
  return String(value || '')
    .replace(/[\r\n\0]+/g, ' ')
    .trim()
    .slice(0, maxLen);
}

function jsonResponse_(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function doGet() {
  return jsonResponse_({ ok: true, service: 'hitech-email-webhook' });
}

function doPost(e) {
  try {
    var expectedSecret = PropertiesService.getScriptProperties().getProperty('WEBHOOK_SECRET');
    if (!expectedSecret || expectedSecret.length < 16) {
      return jsonResponse_({ ok: false, error: 'Server secret not configured' });
    }

    if (!e || !e.postData || !e.postData.contents) {
      return jsonResponse_({ ok: false, error: 'Missing request body' });
    }

    var payload = JSON.parse(e.postData.contents);
    if (!constantTimeEquals_(String(payload.secret || ''), expectedSecret)) {
      return jsonResponse_({ ok: false, error: 'Unauthorized' });
    }

    var to = stripHeaderControls_(payload.to, 254);
    var subject = stripHeaderControls_(payload.subject, MAX_SUBJECT_LENGTH);
    var textBody = String(payload.textBody || '').slice(0, MAX_BODY_LENGTH);
    var htmlBody = String(payload.htmlBody || '').slice(0, MAX_BODY_LENGTH);
    var replyTo = stripHeaderControls_(payload.replyTo || '', 254);

    if (!EMAIL_REGEX.test(to)) {
      return jsonResponse_({ ok: false, error: 'Invalid recipient email' });
    }
    if (!subject || (!textBody && !htmlBody)) {
      return jsonResponse_({ ok: false, error: 'Subject and body are required' });
    }

    var options = {
      name: 'HI-Tech-IT-Solutions',
      body: textBody || 'Please view this message in an HTML-capable email client.',
    };
    if (htmlBody) {
      options.htmlBody = htmlBody;
    }
    if (replyTo && EMAIL_REGEX.test(replyTo)) {
      options.replyTo = replyTo;
    }

    MailApp.sendEmail(to, subject, options.body, options);
    return jsonResponse_({ ok: true });
  } catch (err) {
    console.error('Email webhook error:', err && err.message ? err.message : err);
    return jsonResponse_({ ok: false, error: 'Failed to send email' });
  }
}
