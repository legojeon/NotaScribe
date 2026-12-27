"""NotaScribe desktop application."""
import os, sys, time, traceback, json
from pathlib import Path
if sys.platform=='win32':
    os.environ['QT_PLUGIN_PATH']=str(Path(__file__).resolve().parent/'PySide6'/'plugins')
from PySide6.QtCore import Qt,QSettings,QThread,Signal,QTimer,QStandardPaths,QUrl,QLockFile
from PySide6.QtGui import QDesktopServices,QIcon,QPixmap,QPainter,QPen,QColor
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,
    QFileDialog,QMessageBox,QFrame,QListWidget,QListWidgetItem,QAbstractItemView,QProgressBar,
    QCheckBox,QComboBox,QPlainTextEdit,QSizePolicy)
import local,watch,review,speech

SUPPORTED=watch.AUDIO|watch.PACK
ASSETS=local.ROOT if local.WIN or local.FROZEN else Path(__file__).resolve().parent
STYLE="""
QWidget{font-size:14px;color:#142447;}
QWidget#window{background:#f4f6fb}
QLabel{background:transparent}
QLabel#title{font-size:26px;font-weight:750;letter-spacing:-1px}
QLabel#head{font-weight:700;font-size:16px}
QLabel#small{font-size:13px;color:#506280}
QLabel#badge{font-size:12px;font-weight:650;color:#1f4fcc;background:#e5eeff;border-radius:11px;padding:5px 11px}
QFrame#card{background:white;border:1px solid #dce5e9;border-radius:16px}
QFrame#drop{background:#f0f5ff;border:2px dashed #8fb0fa;border-radius:16px}
QPushButton{background:white;border:1px solid #d4dfe4;padding:9px 14px;border-radius:9px;font-weight:600}
QPushButton:hover{background:#edf3f5;border-color:#96aeb9}
QPushButton#primary{color:white;background:#154fe3;border:1px solid #154fe3}
QPushButton#primary:hover{background:#103ba3}
QPushButton:disabled{color:#93a5ac;background:#f6f8fa;border-color:#edf0f3}
QCheckBox::indicator{width:16px;height:16px;border:1px solid #799697;border-radius:5px;background:white}
QCheckBox::indicator:checked{background:#154fe3;border:2px solid #86a7fc;width:14px;height:14px}
QPushButton#primary:disabled{color:#8498a1;background:#eff4f5;border-color:#eff4f5}
QComboBox{background:white;border:1px solid #b8c9ec;border-radius:8px;padding:8px 10px;color:#17376e;font-weight:600}
QComboBox::drop-down{border:none;width:25px}
QComboBox:hover,QComboBox:focus{border-color:#154fe3}
QComboBox QAbstractItemView{background:white;selection-background-color:#e9f0ff;selection-color:#123ea8;padding:4px}
QCheckBox{spacing:8px;font-weight:650}
QListWidget{background:transparent;border:0;outline:none}
QListWidget::item{padding:10px;border-radius:8px;margin:1px}
QListWidget::item:selected{color:#123ea8;background:#e9f0ff}
QPlainTextEdit{font-size:13px;background:#f6f8fa;border:0;color:#3a5360;padding:7px;border-radius:8px}
QProgressBar{background:#e6edef;height:6px;border:none;border-radius:3px}
QProgressBar::chunk{background:#195bfa;border-radius:3px}
"""
def label(s,kind='',center=False):
    t=QLabel(s)
    t.setTextFormat(Qt.PlainText)
    t.setObjectName(kind)
    if center: t.setAlignment(Qt.AlignCenter)
    return t
def button(s,method,primary=False):
    b=QPushButton(s)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(method)
    if primary:b.setObjectName('primary')
    return b
def row(*widgets):
    h=QHBoxLayout()
    for widget in widgets:
        if widget is None:h.addStretch()
        else:h.addWidget(widget)
    return h
def panel(parent,kind='card',stretch=0):
    box=QFrame()
    box.setObjectName(kind)
    lay=QVBoxLayout(box)
    lay.setSpacing(12)
    lay.setContentsMargins(20,20,20,20)
    parent.addWidget(box,stretch)
    return lay
def short_path(widget,path,width=232):
    widget.setText(widget.fontMetrics().elidedText(str(path),Qt.ElideMiddle,width))
    widget.setToolTip(str(path))
def visit(path):
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

class LanguageSelector(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        # A custom drop-down border suppresses the native Fusion indicator.
        with QPainter(self) as pen:
            pen.setRenderHint(QPainter.Antialiasing)
            pen.setPen(QPen(QColor('#305cb3'),1.7,Qt.SolidLine,Qt.RoundCap))
            x,y=self.width()-16,self.height()//2
            pen.drawLine(x-4,y-2,x,y+2)
            pen.drawLine(x,y+2,x+4,y-2)

class Worker(QThread):
    status=Signal(str)
    def __init__(self,src,out,deep,cpu,language):
        super().__init__()
        self.src,self.out,self.deep,self.cpu=src,out,deep,cpu
        self.language=language
        self.result=None
        self.error=''
    def emit_log(self,s):
        local.check()
        self.status.emit(s)
    def run(self):
        try:
            if self.src is None:
                from accelerator import install
                self.result=install(self.emit_log)
                return
            watch.log=self.emit_log
            review.DEEP=self.deep
            normal=local.BIN/('whisper-cli.exe' if local.WIN else 'whisper-cli')
            gpu=local.CUDA/'whisper-cli.exe'
            review.CLI=gpu if local.WIN and not self.cpu and gpu.is_file() else normal
            for p in (review.CLI,review.FAST,review.FULL,review.VAD,local.FF):
                if not p.is_file(): raise ValueError(f'Missing app file {p.name}')
            if self.src.suffix.lower() in watch.PACK:self.emit_log('Looking for PDFs and audio in the archive…')
            self.result=watch.process(self.src,self.out,self.cpu or (local.WIN and review.CLI==normal),self.language)
            local.check()
        except local.Stop: self.error='Canceled'
        except Exception as e:
            self.error='Canceled' if local.stopped.is_set() else (str(e) or type(e).__name__)
            if sys.stderr: traceback.print_exc()

class Window(QWidget):
    def __init__(self,smoke=None):
        super().__init__()
        self.smoke=smoke
        self.setWindowTitle('NotaScribe')
        self.setObjectName('window')
        self.setStyleSheet(STYLE)
        self.resize(940,690 if local.WIN else 658)
        self.setMinimumSize(836,655 if local.WIN else 630)
        self.setAcceptDrops(True)
        self.jobs=[]
        self.worker=None
        self.closing=False
        self.seen={}
        self.settings=QSettings('NotaScribe','Desktop') if not smoke else QSettings(str(smoke/'options.ini'),QSettings.IniFormat)
        if not smoke and not self.settings.contains('migrated'):
            previous=QSettings('SoriNote','Desktop')
            for option in ('folder','out','cpu','deep'):
                if previous.contains(option) and not self.settings.contains(option):
                    self.settings.setValue(option,previous.value(option))
            self.settings.setValue('migrated',True)
        docs=Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation))
        self.out=smoke/'Output' if smoke else Path(self.settings.value('out',str(docs/'NotaScribe Transcripts')))
        self.folder=self.settings.value('folder','')
        layout=QVBoxLayout(self)
        layout.setContentsMargins(26,21,26,22)
        layout.setSpacing(17)
        logo=label('')
        icon=QPixmap(str(ASSETS/'mark.png')).scaled(112,112,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        icon.setDevicePixelRatio(2)
        logo.setPixmap(icon)
        heading=QWidget()
        stack=QVBoxLayout(heading)
        stack.setSpacing(1)
        stack.setContentsMargins(0,0,0,0)
        stack.addWidget(label('NotaScribe','title'))
        stack.addWidget(label('Transcribe Notability ZIPs & audio','small'))
        self.openfolder=button('Open output folder',self.browse)
        self.language=LanguageSelector()
        self.language.setAccessibleName('Speech language')
        self.language.setMinimumWidth(132)
        self.language.setToolTip('Auto detects speech by section, including lectures that mix Korean and English.')
        for code,title in speech.MODES.items():
            self.language.addItem(title,code)
        default=self.settings.value('language','auto')
        if default not in speech.MODES:
            default='auto'
            self.settings.setValue('language',default)
        if smoke:default='auto'
        self.language.setCurrentIndex(max(0,self.language.findData(default)))
        self.language.currentIndexChanged.connect(lambda _:self.settings.setValue('language',self.language.currentData()))
        layout.addLayout(row(logo,heading,None,label('Language','small'),self.language,self.openfolder))
        body=QHBoxLayout()
        body.setSpacing(16)
        layout.addLayout(body,1)
        left=QVBoxLayout()
        left.setSpacing(14)
        body.addLayout(left)
        drop=panel(left,'drop',1)
        drop.parentWidget().setFixedWidth(318)
        drop.addStretch()
        drop.addWidget(label('Drop ZIPs or audio here','head',True))
        drop.addWidget(label('Leave your Notability ZIP intact.\nOr add MP3, M4A or WAV files.','small',True))
        drop.addLayout(row(None,button('＋  Choose files',self.choose,True),None))
        drop.addStretch()
        opts=panel(left)
        opts.parentWidget().setFixedWidth(318)
        self.deep=QCheckBox('Full second pass')
        self.deep.setToolTip('Off checks flagged passages. On checks the whole recording, including gaps, and usually takes longer.')
        self.deep.setChecked(self.settings.value('deep',False,type=bool))
        self.deep.toggled.connect(lambda v:self.settings.setValue('deep',v))
        opts.addWidget(self.deep)
        opts.addWidget(label('Recheck all audio, including quiet gaps.\nLeave off to recheck flagged parts only.','small'))
        self.cpu=QCheckBox('Use CPU only')
        self.cpu.setChecked(self.settings.value('cpu',False,type=bool))
        self.cpu.toggled.connect(lambda v:self.settings.setValue('cpu',v))
        opts.addWidget(self.cpu)
        if local.WIN and not (local.CUDA/'whisper-cli.exe').is_file():
            self.cuda=button('Install NVIDIA acceleration',self.offer_cuda)
            opts.addWidget(self.cuda)
        self.watchbtn=button('Choose',self.watch_folder)
        self.watchname=label('','small')
        opts.addLayout(row(label('Watch folder','head'),None,self.watchbtn))
        opts.addWidget(self.watchname)
        self.outname=label('','small')
        opts.addLayout(row(label('Output folder','head'),None,button('Change',self.location)))
        opts.addWidget(self.outname)
        self.refresh()
        queue=panel(body,'card',1)
        self.count=label('','small')
        queue.addLayout(row(label('Queue','head'),label('●  On device','badge'),None,self.count))
        self.list=QListWidget()
        self.list.setAcceptDrops(False)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideMiddle)
        self.list.currentRowChanged.connect(self.selection)
        self.list.itemDoubleClicked.connect(self.open_result)
        self.blank=label('Add one or more recordings to start.\nFiles are transcribed one at a time.','small',True)
        queue.addWidget(self.blank,1)
        queue.addWidget(self.list,1)
        self.list.hide()
        self.bar=QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setValue(0)
        queue.addWidget(self.bar)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setAcceptDrops(False)
        self.log.setFixedHeight(125)
        self.log.setPlaceholderText('Each ZIP gets its own folder. NotaScribe uses words from your PDF to estimate page breaks. You can edit the TXT file in any text editor.')
        queue.addWidget(self.log)
        self.cancel=button('Cancel',self.stop)
        self.retry=button('Retry',self.retry_job)
        self.showfile=button('Open result',self.open_result,True)
        queue.addLayout(row(self.cancel,self.retry,None,self.showfile))
        self.selection()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.scan)
        self.timer.start(2500)
    def refresh(self):
        short_path(self.outname,self.out)
        short_path(self.watchname,self.folder or 'Checks files while the app is open.')
        self.watchbtn.setText('Stop' if self.folder else 'Choose')
    def browse(self):
        try: self.out.mkdir(parents=True,exist_ok=True)
        except OSError as e: return QMessageBox.warning(self,'Output folder',str(e))
        visit(self.out)
    def location(self):
        p=QFileDialog.getExistingDirectory(self,'Choose an output folder',str(self.out))
        if p:
            if p==self.folder: return QMessageBox.warning(self,'Output folder','Choose a different folder from your watch folder.')
            self.out=Path(p)
            self.settings.setValue('out',p)
            self.refresh()
    def watch_folder(self):
        if self.folder: self.folder=''
        else:
            p=QFileDialog.getExistingDirectory(self,'Watch this folder for existing and new recordings')
            if not p:return
            if Path(p)==self.out: return QMessageBox.warning(self,'Watch folder','Choose a different folder from your output folder.')
            self.folder=p
        self.settings.setValue('folder',self.folder)
        self.seen.clear()
        self.refresh()
        self.scan()
    def scan(self):
        if not self.folder or self.closing:return
        try:
            current={}
            for p in sorted(Path(self.folder).iterdir()):
                if p.name.startswith('.') or p.suffix.lower() not in SUPPORTED or p.is_symlink() or not p.is_file(): continue
                sig=watch.stamp(p)
                old,at,added=self.seen.get(p,(None,0,False))
                if sig!=old: at,added=time.monotonic(),False
                if not added and time.monotonic()-at>=10:
                    if not self.active(p):
                        self.enqueue(p)
                        added=True
                current[p]=(sig,at,added)
            self.seen=current
            self.refresh()
        except OSError:self.watchname.setText('Folder unavailable. Check permissions.')
    def choose(self):
        files,_=QFileDialog.getOpenFileNames(self,'Choose ZIPs or audio files','','Audio and notes ('+' '.join('*'+s for s in sorted(SUPPORTED))+')')
        for p in files:self.enqueue(Path(p))
    def dragEnterEvent(self,event):
        if any(Path(u.toLocalFile()).suffix.lower() in SUPPORTED for u in event.mimeData().urls()): event.acceptProposedAction()
    def dropEvent(self,event):
        for url in event.mimeData().urls():
            p=Path(url.toLocalFile())
            if p.is_file() and p.suffix.lower() in SUPPORTED:self.enqueue(p)
        event.acceptProposedAction()
    def active(self,p,language=None):
        return any(j['src']==p and j['state'] in ('Running','Queued') and
                   (p is None or language is None or (j['language']==language and
                    j['deep']==self.deep.isChecked() and j['out']==self.out)) for j in self.jobs)
    def enqueue(self,p):
        language=self.language.currentData()
        if self.closing or self.active(p,language):return
        i=len(self.jobs)
        self.jobs.append(dict(src=p,out=self.out,language=language,deep=self.deep.isChecked(),cpu=self.cpu.isChecked(),
                              state='Queued',log=[],result=None))
        self.blank.hide()
        self.list.show()
        self.list.addItem(QListWidgetItem())
        self.paint_job(i)
        if not self.worker:self.start_next()
    def paint_job(self,i):
        job=self.jobs[i]
        p=job['src']
        mode='Full' if job['deep'] else 'Standard'
        text=speech.MODES[job['language']]+' · '+mode+'    '+p.name if p else 'Install NVIDIA acceleration'
        item=self.list.item(i)
        item.setText(f"{job['state']}    {text}")
        item.setToolTip(str(p or 'CUDA 12.4'))
        done=sum(j['state']=='Done' for j in self.jobs)
        self.count.setText(f'{done} of {len(self.jobs)} complete')
        self.selection()
    def start_next(self):
        if self.closing:return self.close()
        for i,job in enumerate(self.jobs):
            if job['state']!='Queued':continue
            local.stopped.clear()
            job['state']='Running'
            self.current=i
            self.list.setCurrentRow(i)
            self.paint_job(i)
            self.bar.setRange(0,0)
            w=Worker(job['src'],job['out'],job['deep'],job['cpu'],job['language'])
            self.worker=w
            w.status.connect(self.update_log)
            w.finished.connect(self.finished)
            w.start()
            return
        self.bar.setRange(0,100)
        self.bar.setValue(100 if self.jobs and all(j['state']=='Done' for j in self.jobs) else 0)
        if self.smoke:QTimer.singleShot(350,self.report)
    def update_log(self,msg):
        self.jobs[self.current]['log'].append(msg)
        if self.list.currentRow()==self.current:self.log.appendPlainText(msg)
    def finished(self):
        i=self.current
        job=self.jobs[i]
        w=self.worker
        if w.error:
            job['state']='Canceled' if w.error=='Canceled' else 'Failed'
            self.update_log(w.error)
        else:
            job.update(state='Done',result=w.result)
            self.update_log('Done · '+str(w.result))
            if not job['src']: self.cuda.hide()
        w.deleteLater()
        self.worker=None
        self.paint_job(i)
        self.start_next()
    def selection(self,*_):
        i=self.list.currentRow()
        job=self.jobs[i] if i>=0 else None
        self.showfile.setEnabled(bool(job and job['result']))
        self.cancel.setEnabled(bool(job and job['state'] in ('Running','Queued')))
        self.retry.setEnabled(bool(job and job['state'] in ('Failed','Canceled')))
        if job:
            self.log.setPlainText('\n'.join(job['log'][-100:]))
            self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
    def open_result(self,*_):
        i=self.list.currentRow()
        if i>=0 and self.jobs[i]['result']:visit(self.jobs[i]['result'])
    def retry_job(self):self.enqueue(self.jobs[self.list.currentRow()]['src'])
    def stop(self):
        i=self.list.currentRow()
        job=self.jobs[i]
        if job['state']=='Queued':job['state']='Canceled'
        elif job['state']=='Running':
            job['state']='Stopping'
            local.abort()
        self.paint_job(i)
    def offer_cuda(self):
        if QMessageBox.question(self,'NVIDIA acceleration','Download the CUDA 12.4 engine from GitHub (735 MB)? Recordings and PDFs stay on this device.')==QMessageBox.Yes:
            self.enqueue(None)
    def closeEvent(self,event):
        if self.worker:
            event.ignore()
            if not self.closing and QMessageBox.question(self,'Quit NotaScribe','Cancel the current transcription and all queued files, then quit?')==QMessageBox.Yes:
                self.closing=True
                local.abort()
        else:event.accept()
    def report(self):
        self.grab().save(str(self.smoke/'window.png'))
        (self.smoke/'jobs.json').write_text(json.dumps(self.jobs,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
        QApplication.exit(int(any(j['state']!='Done' for j in self.jobs)))

def main():
    os.umask(0o077)
    app=QApplication(sys.argv)
    app.setApplicationName('NotaScribe')
    app.setStyle('Fusion')
    from PySide6.QtGui import QPalette,QColor
    palette=app.style().standardPalette()
    palette.setColor(QPalette.Window,QColor('#f4f6fb'))
    palette.setColor(QPalette.Base,QColor('white'))
    palette.setColor(QPalette.Text,QColor('#142447'))
    palette.setColor(QPalette.WindowText,QColor('#142447'))
    palette.setColor(QPalette.Button,QColor('white'))
    palette.setColor(QPalette.ButtonText,QColor('#142447'))
    app.setPalette(palette)
    app.setWindowIcon(QIcon(str(ASSETS/'mark.png')))
    smoke=Path(sys.argv[2]).resolve() if len(sys.argv)>2 and sys.argv[1]=='--smoke' else None
    if smoke:smoke.mkdir(parents=True,exist_ok=True)
    else:
        lock=QLockFile(str(Path(QStandardPaths.writableLocation(QStandardPaths.TempLocation))/'NotaScribe-local.lock'))
        if not lock.tryLock(0):
            QMessageBox.information(None,'NotaScribe','NotaScribe is already open.')
            return 0
    win=Window(smoke)
    win.show()
    if smoke:
        QTimer.singleShot(100,lambda:win.grab().save(str(smoke/'start.png')))
        def begin():
            win.deep.setChecked(False)
            for name in sys.argv[3:]:
                if name=='--deep':win.deep.setChecked(True)
                elif name=='--standard':win.deep.setChecked(False)
                elif name.startswith('--language='):
                    idx=win.language.findData(name.split('=',1)[1])
                    if idx<0:raise ValueError('Invalid test language')
                    win.language.setCurrentIndex(idx)
                else: win.enqueue(Path(name).resolve())
            if not win.jobs:win.report()
        QTimer.singleShot(300,begin)
    return app.exec()
if __name__=='__main__':sys.exit(main())
