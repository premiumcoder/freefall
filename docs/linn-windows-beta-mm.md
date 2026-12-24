# LINN AI Assistant — Windows Beta အသုံးပြုရန်

Freefall မူရင်း Rust Windows client နှင့် Python brain ကို အခြေခံထားသည့်
LINN AI Assistant 0.1.0 Beta ဖြစ်သည်။ မူရင်း Freefall ကို uninstall
လုပ်ရန်မလိုပါ။ LINN Beta တွင် သီးခြား Start menu entry နှင့် install
directory ရှိသည်။

## ၁။ Windows တွင် လိုအပ်ချက်

- Windows 10/11 x64 (ပထမဆုံး စမ်းသပ်ရန် Windows 11 x64 ကို ဦးစားပေးပါ)။
- [တရားဝင် Python](https://www.python.org/downloads/windows/) မှ full CPython
  3.13 x64 ကို Tcl/Tk နှင့် Python Launcher (`py.exe`) ပါဝင်အောင် install
  လုပ်ပါ။ Embeddable Python တစ်ခုတည်းနှင့် GUI မပွင့်ပါ။
- PowerShell မှ အောက်ပါအတိုင်း စစ်ဆေးပါ။ `64` ဟုပြပြီး Tk version
  ထွက်လာပါက လိုအပ်သည့် runtime အဆင်သင့်ဖြစ်သည်။

```powershell
py -3.13 -I -c "import struct, tkinter; print(struct.calcsize('P')*8, tkinter.TkVersion)"
```

Internet သို့မဟုတ် API key မလိုဘဲ offline test mode ကို စမ်းနိုင်သည်။
တကယ် AI model အသုံးပြုရန် သက်ဆိုင်ရာ provider သို့မဟုတ် local server လိုအပ်သည်။

## ၂။ Installer ရယူခြင်း

1. [LINN Windows Beta Actions](https://github.com/premiumcoder/freefall/actions/workflows/linn-windows-beta.yml)
   တွင် `myanmar-windows` branch ၏ **Success** ဖြစ်သည့် run ကိုသာ ရွေးပါ။
2. Artifacts မှ `LINN-AI-Assistant-Windows-Beta-x64` ကို download လုပ်ပြီး
   ZIP ကို ဖြည်ပါ။ GitHub sign-in လိုအပ်နိုင်သည်။ Artifact သက်တမ်း 14 ရက်။
3. MSI နှင့်အတူ SHA-256 checksum ဖိုင် ပါဝင်သည်။ PowerShell တွင် MSI ဖိုင်
   ရှိသော folder ကို ဖွင့်ပြီး checksum ကို နှိုင်းစစ်ပါ။

```powershell
Get-FileHash -Algorithm SHA256 .\LINN-AI-Assistant-0.1.0-x64.msi
Get-Content .\LINN-AI-Assistant-0.1.0-x64.msi.sha256
```

Hash နှစ်ခု မတူပါက install မလုပ်ပါနှင့်။ Beta သည် code signing မပြုလုပ်ရသေးသဖြင့်
Windows security က ပိတ်ဆို့ပါက system protection ကို မပိတ်ပါနှင့်။

## ၃။ Install နှင့် ပထမဆုံးသုံးခြင်း

1. MSI ကို double-click လုပ်၍ license နှင့် Windows Installer ညွှန်ကြားချက်များကို
   ဖတ်ပါ။ Per-machine install အတွက် Windows ၏ installation approval လိုနိုင်သည်။
2. Start menu မှ **LINN AI Assistant Beta** ကိုဖွင့်ပါ။ App ကို Run as
   administrator လုပ်ရန် မလိုပါ။
3. မူလ profile `fake:demo` အတိုင်း **Check connection** ကို နှိပ်ပါ။
4. **Fixture preview** ကို စမ်းပါ။ ဤ test သည် desktop အစစ်ကို မထိန်းချုပ်ပါ။
5. Model settings မှ သုံးလိုသော model provider နှင့် exact vision-capable model
   ID ကို ရွေးပါ။ Hosted provider သုံးပါက key လိုအပ်ပြီး usage ကုန်ကျစရိတ် ရှိနိုင်သည်။
   Key ကို GitHub၊ task text သို့မဟုတ် log ထဲ မထည့်ပါနှင့်။ Profile သည် session အတွက်သာ။

## ၄။ စမ်းသပ် task

အရေးကြီးဖိုင်များမပါသော Notepad သို့မဟုတ် စမ်းသပ် browser window ကို ဖွင့်ပါ။
App executable name (ဥပမာ `notepad`) နှင့် command ကို ရိုက်ပါ။ မြန်မာ command
အချို့ကို မူရင်း Freefall instant command aliases နှင့် ချိတ်ထားသည်။
**Private dry-run** ဖြင့် plan ကို ဦးစွာ စစ်ဆေးပါ။ Model နှင့် recipient
disclosure ကို ဖတ်ပါ။ အဆင်ပြေမှသာ **Run background** နှင့် console တွင်
`RUN` ကို အသုံးပြုပါ။ Live task တွင် တကယ် click/type လုပ်နိုင်သည်။ Task
သို့မဟုတ် app ပြောင်းလဲပါက review ထပ်လုပ်ရန်လိုသည်။ Esc နှစ်ကြိမ်နှိပ်၍
ရပ်နိုင်သည်။ ပုံမှန် non-elevated window ဖြင့် စမ်းသပ်ပါ။

## ၅။ Voice input (optional)

Voice input သည် manual record → transcribe → review → task text အဆင့်များ
သာဖြစ်သည်။ Wake word၊ အမြဲနားထောင်ခြင်းနှင့် voice မှ အလိုအလျောက် task run
ခြင်း မပါဝင်ပါ။ Microphone အတွက် full Python environment တွင်
`sounddevice==0.5.6` လိုအပ်သည်။ Default local Whisper အသုံးပြုမည်ဆိုပါက
multilingual Whisper server သီးသန့်ဖွင့်ထားရမည်။ Hosted transcription ရွေးပါက
audio မပို့မီ recipient ကို စစ်ဆေးပါ။

## ၆။ ပြဿနာတက်လျှင်

- GUI မပွင့်ပါက Python 3.13 x64 + Tk နှင့် Python Launcher ကို စစ်ပါ။
- Check connection မအောင်ပါက installer, packaged runtime နှင့် app console
  error ကို စစ်ပါ။ အခြား Freefall brain သို့ မသိဘဲ fallback မလုပ်ပါ။
- Windows Settings → Apps → Installed apps တွင် **LINN AI Assistant Beta**
  ကို သီးခြား uninstall လုပ်နိုင်သည်။
- Error log, screenshot သို့မဟုတ် bug report ပို့ရာတွင် API key၊ sensitive task
  text နှင့် ကိုယ်ရေးအချက်အလက်များ မပါဝင်စေရန် စစ်ပါ။

**Beta အကန့်အသတ်:** CI အောင်မြင်မှုသည် offline GUI initialization, native
authenticated fake fixture နှင့် install/uninstall စမ်းသပ်မှုများကို အတည်ပြုခြင်း
ဖြစ်သည်။ Windows desktop အစစ်၊ live apps၊ hosted providers၊ microphone နှင့်
display မျိုးစုံပေါ်တွင် production validation မဟုတ်ပါ။ System tray၊ Wake word၊
official logo နှင့် digital code signing မပြီးသေးပါ။

အသေးစိတ်: [Windows GUI and packaging notes](../clients/windows/DESKTOP_GUI.md)
