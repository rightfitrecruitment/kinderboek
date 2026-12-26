"""Eigen ketenproef van de hoofdsessie: profiel 1.2 -> vormcontrole -> inzending -> productie -> kamerplan -> masker en proefplaat
-> schilderen (mock) -> terugplakken -> import -> V2-opmaak -> review-PDF -> oordeel -> vrijgegeven boek. Alles nagebootst."""
import sys, time, hashlib, json
from pathlib import Path
BOOM=Path(sys.argv[1]); UIT=Path(sys.argv[2]); UIT.mkdir(parents=True, exist_ok=True)
sys.path[:0]=[str(BOOM/"src"),str(BOOM/"tests")]
from kinderboek import engine, profiles
from kinderboek.core import Backend
from kinderboek.core.rooms import room_plate_key
from kinderboek.core.taxonomy import V2_PAPER_COLOR
from kinderboek.engine import plates, rooms, standards
from kinderboek.engine.layout import cover_geometry
from kinderboek.engine.printspec import pixels_for
from kinderboek.services import types as T, mock
from kinderboek.services.testing import no_network
import engine_helpers as H
t0=time.time()
def zeg(*a): print(f"{time.time()-t0:5.1f}s",*a)
NAAM=sys.argv[3] if len(sys.argv)>3 else "noah"; MAAT=sys.argv[4] if len(sys.argv)>4 else "2K"
with no_network():
    b=Backend(UIT/"data"); contract=standards.load("intake_contract","1.2")
    prof=profiles.load_profile(NAAM); PL=prof.submission["payload"]; zeg("vorm:", standards.check_intake_shape(PL, contract))
    r=b.intake.receive(**prof.submission,contract_version="1.2",title=f"Ketenproef {NAAM}",actor="Proef Persoon")
    pid=r.submission.project_id
    from kinderboek.engine.context import JobConfig
    zeg("project",pid,"| inzending",r.submission.id)
    R=standards.load("rooms"); vs=rooms.room_views(R); zeg("kijkhoeken:",len(vs))
    fout=[k for k,v in vs.items() if v.room!=rooms.NO_ROOM and room_plate_key(v.room,v.view,v.light)!=k]; zeg("sleutels die de kern anders maakt:",fout)
    wensen=[rooms.ViewWish(1,room="living_room"),rooms.ViewWish(2,distance="close"),rooms.ViewWish(3),rooms.ViewWish(4,room="child_room"),rooms.ViewWish(5,room="child_room",light="evening"),rooms.ViewWish(6),rooms.ViewWish(7,distance="far"),rooms.ViewWish(8)]
    plan=rooms.choose_views(wensen,R); zeg("problemen kamerplan:",plan.problems,[(c.spread,c.plate_key) for c in plan.choices])
    zeg("nagelopen:",rooms.view_problems([c.plate_key for c in plan.choices],R))
    maat=plates.plate_size(MAAT); schilder=mock.MockImageProvider(); project=b.projects.get(pid)
    scenes=[]
    for i,(c,tekst) in enumerate(zip(plan.choices,H.V2_TEXTS)):
        v=vs[c.plate_key]; basis=plates.proof_plate(v,maat) if v.room!=rooms.NO_ROOM else plates.paper_plate(maat)
        vlak=[z for z in v.paint_zones if z.fits!="baby"][:2]; masker=plates.build_mask(vlak,maat)
        beeld=lambda d,l: T.ImageInput(data=d,mime_type="image/png",label=l,sha256=hashlib.sha256(d).hexdigest())
        vraag=T.ImageRequest(task="scene_art",prompt="Proefvraag voor de keten.",aspect_ratio="2:1",image_size=MAAT,base_image=beeld(basis,"ROOM_PLATE"),mask=beeld(masker,"MASK"))
        ctx=T.CallContext(idempotency_key=f"k{i}",purpose="scene_art",attempt_no=1,role="illustrator",request_hash=T.request_hash(vraag))
        a=schilder.generate(vraag,ctx); png=a.image if isinstance(a.image,bytes) else getattr(a.image,"data",a.image)
        rap=plates.paste_back(basis,png,masker); na=plates.count_changed_outside(basis,rap.png,masker)
        zeg("plaat",i+1,c.plate_key,f"{rap.width}x{rap.height}","buiten vlak veranderd:",rap.changed_outside,na,"| model kleurde ernaast:",rap.model_changed_outside)
        sc,im=H.add_scene(b,project,f"Plaat {i+1}",tekst,data=rap.png); scenes.append(sc)
    (UIT/"laatste-plaat.png").write_bytes(rap.png)
    portret=H.approve_image(b,b.images.import_generated(pid,H.v2_artwork(variant=8),"portret.png"))
    kaft=H.approve_image(b,b.images.import_generated(pid,H.picture(H.COVER_150,"#E0C0B0"),"kaft.png"))
    op=engine.v2_layout(s.id for s in scenes)
    op.update(title="Ketenproef",dedication="Voor "+NAAM.title(),portrait={"image_id":portret.id,"names":["mama","papa",NAAM.title()]},
      search={"items":[{"text":f"ding {n}","scene_id":s.id,"x":0.66,"y":0.5} for n,s in enumerate(scenes[:5],1)]},
      talk={"questions":["Wat zie jij?","Wie zit er op de bank?"],"drawing_prompt":"Teken jouw eigen bal."},cover={**op["cover"],"image_id":kaft.id})
    b.books.save_layout(pid,op); H.confirm_spec(b)
    pl=engine.build_plan(b,pid); zeg("bladzijden:",pl.page_count,"| bevindingen:",[(str(f.severity),f.code) for f in pl.findings])
    ex=engine.export_output(b,pid,"review",actor="Proef Persoon",is_mock=True); pdf=b.books.read_export(ex,"interior"); (UIT/"review.pdf").write_bytes(pdf)
    zeg("review-export",ex.id,ex.kind)
    b.books.record_review(pid,"approved",pl.fingerprint,"Proef Persoon")
    try:
        vr=engine.export_output(b,pid,"released",actor="Proef Persoon",is_mock=True); zeg("vrijgegeven:",vr.id,vr.kind)
    except Exception as e: zeg("vrijgeven tegengehouden:",type(e).__name__,str(e)[:300])
    try: engine.export_output(b,pid,"final",actor="Proef Persoon",is_mock=True); zeg("FOUT: mock als drukklaar!")
    except Exception as e: zeg("drukklaar geweigerd (goed):",str(e)[:160])
    zeg("integriteit:",b.check_integrity())
    from kinderboek.engine import pdf as P
    print(type(pdf), len(pdf) if hasattr(pdf,'__len__') else '')
