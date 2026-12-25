# LINN AI Assistant — Windows Beta အသုံးပြုရန်

Freefall မူရင်း Rust Windows client နှင့် Python brain ကို အခြေခံထားသည့်
LINN AI Assistant 0.5.0 Beta ဖြစ်သည်။ မူရင်း Freefall ကို uninstall
လုပ်ရန်မလိုပါ။ LINN Beta တွင် သီးခြား Start menu entry နှင့် install
directory ရှိသည်။

## ၁။ Windows တွင် လိုအပ်ချက်

- Windows 10/11 x64 (ပထမဆုံး စမ်းသပ်ရန် Windows 11 x64 ကို ဦးစားပေးပါ)။
- **Beta 0.2.0** မှစပြီး Python၊ Tcl/Tk၊ Python Launcher နှင့် microphone
  package များကို သီးသန့်တပ်ဆင်ရန် မလိုပါ။ MSI တွင် ကိုယ်ပိုင် Python runtime၊
  Tcl/Tk နှင့် အသံဖမ်းရန် လိုအပ်သည့် library များ ပါဝင်သည်။
- Beta 0.1.0၊ 0.2.0၊ 0.3.0 သို့မဟုတ် 0.4.0 ကို အသုံးပြုနေပါက app ကို ပိတ်ပြီး 0.5.0 MSI ကို တပ်ဆင်ပါ။
  0.1.0 အတွက် Python 3.13 x64 နှင့် Tk သီးခြား လိုအပ်သည်။

Internet သို့မဟုတ် API key မလိုဘဲ offline test mode ကို စမ်းနိုင်သည်။
တကယ် AI model အသုံးပြုရန် သက်ဆိုင်ရာ provider သို့မဟုတ် local server လိုအပ်သည်။

## ၂။ Installer ရယူခြင်း

1. [LINN Windows Beta Actions](https://github.com/premiumcoder/freefall/actions/workflows/linn-windows-beta.yml)
   တွင် `myanmar-windows` branch ၏ **Success** ဖြစ်သည့် run ကိုသာ ရွေးပါ။
2. Artifacts မှ `LINN-AI-Assistant-0.5.0-Windows-x64` ကို download လုပ်ပြီး
   ZIP ကို ဖြည်ပါ။ GitHub sign-in လိုအပ်နိုင်သည်။ Artifact သက်တမ်း 14 ရက်။
3. MSI နှင့်အတူ SHA-256 checksum ဖိုင် ပါဝင်သည်။ PowerShell တွင် MSI ဖိုင်
   ရှိသော folder ကို ဖွင့်ပြီး checksum ကို နှိုင်းစစ်ပါ။

```powershell
Get-FileHash -Algorithm SHA256 .\LINN-AI-Assistant-0.5.0-x64.msi
Get-Content .\LINN-AI-Assistant-0.5.0-x64.msi.sha256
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

### Windows မှာ အမြန်ခေါ်သုံးရန်

- App ဖွင့်ထားစဉ် **Ctrl + Alt + Space** သို့မဟုတ် system tray icon ဖြင့် ပြန်ခေါ်ပါ။ Shortcut အလုပ်မလုပ်ပါက tray icon ကို သုံးပါ။
- **Hide** ဖြင့် ခဏဖျောက်နိုင်သည်။ X နှိပ်လျှင် app ပိတ်မည်။
- **Scroll down** ကို နှိပ်၍ မြန်မာစာ နမူနာထည့်ပါ။ **Enter** နှိပ်လျှင် demo မှာ Fixture preview ဖြစ်ပြီး အခြား model များမှာ Private dry-run ဖြစ်သည်။ Live အလိုအလျောက် မလုပ်ပါ။
- App စာရင်းဖွင့်လျှင် လက်ရှိဖွင့်ထားသော app အမည်များကို ရွေးနိုင်သည်။ မတွေ့ပါက အမည်ကို တိုက်ရိုက်ရိုက်ပါ။
- **Activity** တွင် လက်ရှိ session ၏ နောက်ဆုံး အလုပ် ၂၀ အထိ ပြသည်။ **Details** မှ မှတ်တမ်းကြည့်ပြီး **Clear** ဖြင့် ရှင်းနိုင်သည်။ Exit 0 သည် အလုပ်ပြီးမြောက်ကြောင်း အာမခံချက် မဟုတ်ပါ။

## ၄။ စမ်းသပ် task

အရေးကြီးဖိုင်များမပါသော Notepad သို့မဟုတ် စမ်းသပ် browser window ကို ဖွင့်ပါ။
App executable name (ဥပမာ `notepad`) နှင့် command ကို ရိုက်ပါ။ မြန်မာ command
အချို့ကို မူရင်း Freefall instant command aliases နှင့် ချိတ်ထားသည်။
**Private dry-run** ဖြင့် plan ကို ဦးစွာ စစ်ဆေးပါ။ Model နှင့် recipient
disclosure ကို ဖတ်ပါ။ အဆင်ပြေမှသာ **Run background** နှင့် console တွင်
`RUN` ကို အသုံးပြုပါ။ Live task တွင် တကယ် click/type လုပ်နိုင်သည်။ Task
သို့မဟုတ် app ပြောင်းလဲပါက review ထပ်လုပ်ရန်လိုသည်။ Esc နှစ်ကြိမ်နှိပ်၍
ရပ်နိုင်သည်။ ပုံမှန် non-elevated window ဖြင့် စမ်းသပ်ပါ။

## ၅။ အသံနဲ့ PC ကို တိုက်ရိုက်ထိန်းရန်

1. **Voice control → Windows Speech · English (offline) → Enable F8** ကို နှိပ်ပါ။ Windows English Speech recognizer ရှိရပါမည်။ API key မလိုပါ။
2. **F8** ကို ဖိထားပါ။ Listening ပေါ်လာရင် **Open Calculator** ဟု ပြောပြီး F8 လွှတ်ပါ။ ၁၅ စက္ကန့်အတွင်း ပြောပါ။ Demo profile မှာပါ တကယ်လုပ်ပေးပါသည်။
3. Chrome သို့မဟုတ် Edge ကို ဖွင့်ပါ။ Mouse ကို စာမျက်နှာပေါ်ထားပြီး F8 ဖိ၍ **Scroll down** ဟုပြောပြီး လွှတ်ပါ။ လုပ်ဆောင်ချိန်အထိ ထို window ကို ဖွင့်ထားပါ။ App ရွေးထားသည့် စာရိုက်အကွက်နှင့် သီးခြားဖြစ်သည်။
4. ဖျက်သိမ်းရန် အသံသွင်းနေစဉ် သို့မဟုတ် အသံစိစစ်နေစဉ် **Esc** နှိပ်ပါ။ ပိတ်ရန် **F8 on · Disable** နှိပ်ပါ သို့မဟုတ် F8 ဖိပြီး **Stop listening** ပြောပါ။

**Test mic** ကို နှိပ်ပြီး ၃ စက္ကန့်အတွင်း စကားပြောပါ။ အသံအဝင်ကို စစ်ရုံသာဖြစ်ပြီး မည်သည့်အမိန့်မှ မလုပ်ပါ။ F8 ဖွင့်ထားလျှင် “Can you hear me?” ပြောပြီး စာဖြင့်တုံ့ပြန်မှုကို ကြည့်နိုင်သည်။

**Open Notepad ကို မမှတ်မိလျှင်** Voice control ထဲတွင် Windows Speech နှင့် **open notepad** ကိုရွေးပါ။ **Teach phrase** နှိပ်ပြီး ပြောနေကျ စကားတိုတစ်ခုကို တစ်ကြိမ်ပြောပါ။ **Record again** နှိပ်ပြီး တူညီသောစကားကို ထပ်ပြောပါ။ Learned ပြလျှင် **Enable F8** နှိပ်ပါ။ F8 ဖိပြီး ထိုစကားကို ပြောကာ လွှတ်ပါ။ အသံဆင်တူလျှင် မှားပြီး ဖွင့်နိုင်သဖြင့် သီးခြားစကားလုံးကို သုံးပါ။ တစ်ကြိမ်လျှင် Notepad သို့မဟုတ် Calculator အတွက် တစ်ခုသာ သင်ပေးနိုင်သည်။ အသံပုံစံကို app ပိတ်ချိန် သို့မဟုတ် F8 ပိတ်ချိန်အထိသာ မှတ်ထားသည်။

| နေရာ | အမိန့် |
|---|---|
| Windows | Open Notepad, Open Calculator, Volume up, Volume down |
| Browser နှင့် Notepad | Scroll up, Scroll down, Zoom in, Zoom out |
| Chrome, Edge, Firefox, Brave, Opera, Vivaldi | Next tab, Previous tab, New tab, Find, Go back, Go forward |

မြန်မာလို အသုံးပြုရန် **Local Whisper** နှင့် ကိုယ်ပိုင် multilingual Whisper server ကို `http://127.0.0.1:8178/v1` မှာ ဖွင့်ထားပါ။ သို့မဟုတ် OpenAI key ဖြင့် **OpenAI transcription** ရွေးနိုင်သည်။ **Myanmar** ရွေးပြီး “အောက်ကိုဆွဲပေးပါ”၊ “ချဲ့ပေးပါ”၊ “နောက် tab” ဟု စမ်းပါ။ F8 လွှတ်သည့်အခါ အသံကို ရွေးထားသည့် service ထံ တိုက်ရိုက်ပို့မည်။ OpenAI အတွက် အသုံးပြုခရှိနိုင်သည်။ ပို့ပြီးသော အသံကို ပြန်ရုပ်သိမ်း၍ မရပါ။

အသံမှားဖမ်းနိုင်သည်။ ခွင့်ပြုထားသော အမိန့်များသာ တစ်ကြိမ်တစ်ခု တိုက်ရိုက်အလုပ်လုပ်မည်။ ဖိုင်ဖျက်ခြင်း၊ စာပို့ခြင်း၊ မည်သည့်အရာကိုမဆို ကလစ်နှိပ်ခြင်း မပါဝင်ပါ။ စာသားအဖြစ်သာ ဖြည့်လိုလျှင် **Dictate text** ကို သုံးပါ။

## ၆။ ပြဿနာတက်လျှင်

- GUI မပွင့်ပါက MSI မှ Repair လုပ်ပါ။ ကိုယ်ပိုင် Python တပ်ဆင်ရန် မလိုပါ။
- Check connection မအောင်ပါက installer, packaged runtime နှင့် app console
  error ကို စစ်ပါ။ အခြား Freefall brain သို့ မသိဘဲ fallback မလုပ်ပါ။
- Windows Settings → Apps → Installed apps တွင် **LINN AI Assistant Beta**
  ကို သီးခြား uninstall လုပ်နိုင်သည်။
- Error log, screenshot သို့မဟုတ် bug report ပို့ရာတွင် API key၊ sensitive task
  text နှင့် ကိုယ်ရေးအချက်အလက်များ မပါဝင်စေရန် စစ်ပါ။

**Beta အကန့်အသတ်:** CI အောင်မြင်မှုသည် offline GUI initialization, native
authenticated fake fixture နှင့် install/uninstall စမ်းသပ်မှုများကို အတည်ပြုခြင်း
ဖြစ်သည်။ Windows desktop အစစ်၊ live apps၊ hosted providers၊ microphone နှင့်
display မျိုးစုံပေါ်တွင် production validation မဟုတ်ပါ။ Wake word၊
official logo နှင့် digital code signing မပြီးသေးပါ။

အသေးစိတ်: [Windows GUI and packaging notes](../clients/windows/DESKTOP_GUI.md)
