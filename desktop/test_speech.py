"""Offline regressions for language routing and integration test output."""
import json, os, tempfile, unittest, wave, re
from pathlib import Path
from unittest.mock import patch
import review, speech, watch, glossary
from test_import import fake

class Routing(unittest.TestCase):
    def test_defaults_and_queue(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from app import QApplication,Window
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            from PySide6.QtCore import QSettings
            opts=QSettings(str(Path(tmp)/'options.ini'),QSettings.IniFormat)
            opts.setValue('language','mixed')
            opts.sync()
            window=Window(Path(tmp))
            self.assertEqual(window.settings.value('language'),'auto')
            self.assertEqual([window.language.itemData(i) for i in range(window.language.count())],['auto','ko','en'])
            self.assertEqual(window.language.currentData(),'auto')
            window.start_next=lambda:None
            src=Path(tmp)/'lecture.wav'
            for i,mode in enumerate(speech.MODES):
                window.language.setCurrentIndex(i)
                window.enqueue(src)
                window.enqueue(src)
                self.assertEqual(window.settings.value('language','auto'),mode)
            self.assertEqual([j['language'] for j in window.jobs],list(speech.MODES))
            window.close()
    def test_output_independence(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(watch,'transcribe',side_effect=fake) as decode,patch.object(watch,'log'):
            src=Path(tmp)/'lecture.wav'
            src.write_bytes(b'a')
            out=Path(tmp)/'out'
            names=[watch.process(src,out,False,mode) for mode in speech.MODES]
            self.assertEqual(len(set(names)),3)
            self.assertEqual(watch.process(src,out,True),names[0])
            self.assertEqual(decode.call_count,3)
            with patch.object(review,'DEEP',True):
                deep=watch.process(src,out,False,'auto')
                self.assertNotIn(deep,names)
                self.assertEqual(watch.process(src,out,False,'auto'),deep)
            self.assertEqual(decode.call_count,4)
    def test_full_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'zero.wav'
            with wave.open(str(path),'wb') as f:
                f.setparams((1,2,16000,0,'NONE',''))
                f.writeframes(bytes(32000*93))
            with wave.open(str(path)) as f:
                z=[(250,5100),(5500,9800),(43400,89000)]
                spans=list(speech.windows(f,z,93000,'ko'))
                self.assertGreater(len(spans),4)
                self.assertLessEqual(max(b-a for a,b in spans),14000)
                full=list(speech.full_spans(f,[(a,b,'ko') for a,b in spans],93000))
                self.assertEqual((full[0][0],full[-1][1]),(0,93000))
                self.assertTrue(all(a<b for a,b,_ in full))
                self.assertTrue(all(p[1]==q[0] for p,q in zip(full,full[1:])))
    def test_auto_bilingual_review(self):
        g=glossary.Glossary([('Slide 1','MDP\ngradient descent\n강화 학습')])
        for primary in ('ko','en'):
            with tempfile.TemporaryDirectory() as tmp:
                wav=Path(tmp)/'example.wav'
                with wave.open(str(wav),'wb') as f:
                    f.setparams((1,2,16000,0,'NONE',''))
                    f.writeframes(bytes(32000*24))
                def decode(paths,model,cpu,log,prompt='',**kw):
                    if kw.get('scan'):
                        self.assertTrue(kw['short_pauses'])
                        kw['detected'].append(primary)
                        return [],[(0,24000)]
                    self.assertIn('MDP',prompt)
                    kw['detected'].extend([primary]*len(paths))
                    return [[review.Cue(0,3000,'오늘은 gradient descent를 배웁니다.')] for _ in paths],[]
                with patch.object(review,'decode',side_effect=decode),patch.object(review,'recheck',return_value={}) as check:
                    review.run(wav,True,g,lambda _:None,'auto')
                    _,cues,*_,regions=check.call_args.args
                    self.assertGreater(len(regions),1)
                    self.assertLessEqual(max(b-a for a,b,_ in regions),14000)
                    self.assertTrue(all('Korean and English in one passage' in c.why for c in cues))
    def test_router(self):
        def recognize(paths,*_,language,**kw):
            return [(language,p) for p in paths],[]
        with patch.object(review,'decode',recognize):
            langs=['en','ko','en','ko']
            grouped=speech.second_batch(range(4),langs,'auto',False,glossary.Glossary(),print)
            self.assertEqual(grouped,list(zip(langs,range(4))))
            forced=speech.second_batch(range(4),langs,'en',False,glossary.Glossary(),print)
            self.assertEqual(forced,[('en',i) for i in range(4)])
    def test_pdf_corroboration(self):
        g=glossary.Glossary([('Slide 1','과제 제출 마감')])
        c=review.Cue(0,3600,'화재 제출 마감은 금요일 밤 11시 59분입니다.',score=.98,why=['Time or date'])
        for text,accept in [('과제 제출 마감은 금요일 밤 11시 59분입니다.',True),
                            ('과제 제출 마감은 금요일 밤 10시 59분입니다.',False),
                            ('과제 제출 마감은 화요일 밤 11시 59분입니다.',False),
                            ('과제 제출 마감은 금요일 오후 11시 59분입니다.',False)]:
            selected,_,_=review.decide(c,[review.Cue(0,3600,text,.9)],g)
            self.assertEqual(selected[0].text,text if accept else c.text)
    def test_pdf_terms(self):
        g=glossary.Glossary([('Notes 1','MDP\ngradient descent\n강화 학습')])
        self.assertEqual(speech.acronym_hint(g,'MVP를 정의합니다'),'MDP (엠 디 피).')
        self.assertFalse(speech.acronym_hint(g,'MLP comes next'))
        self.assertFalse(speech.acronym_hint(glossary.Glossary(),'MVP를 정의합니다'))
        self.assertNotRegex(speech.hints(g,'en'),'[가-힣]')
        self.assertTrue(speech.bilingual(speech.hints(g,'auto')))
        keep,_,_=review.decide(review.Cue(0,3000,'주제는 Gradient Descent입니다.'),[review.Cue(0,3000,'주제는 경사하강법입니다.')],g)
        self.assertIn('Gradient Descent',keep[0].text)

if __name__=='__main__':unittest.main()
