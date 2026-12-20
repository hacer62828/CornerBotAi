#!/usr/bin/env python3
"""Search public, no-login 3D libraries and download a licensed GLB model."""
import argparse, io, json, re, sys, urllib.parse, urllib.request, zipfile
from pathlib import Path

UA = "CornerBotAI/1.0 (https://github.com/hacer62828/CornerBotAi; public 3D model importer)"
STOP = {"make","create","build","model","generate","a","an","the","of","for","please","with","from","in","on","to","3d","realistic","high","quality","object","model","yellow","gold","blue","black","white","green","red","silver","grey","gray","orange","purple","pink","brown","realistic","detailed","detailedly","high","low","poly","quality"}
CATEGORY_TERMS = {
    "vehicle": ["car", "cars", "vehicle", "vehicles", "automobile", "truck", "motorcycle", "bus", "rally", "racing", "racecar", "coupe", "sedan", "suv", "pickup", "convertible", "hatchback", "wagon", "van", "supercar", "sports", "ssc", "ferrari", "porsche", "lamborghini", "bugatti", "mustang", "bmw", "audi", "toyota", "honda", "nissan", "tesla", "mercedes", "koenigsegg", "mclaren", "ultimate", "aero"],
    "arena": ["arena", "arenas", "battle", "battleground", "battlegrounds", "stadium", "stadiums", "demolition", "derby", "combat", "colosseum", "paintball", "laser", "airsoft", "game map", "game level"],
    "environment": ["city", "cities", "beach", "beaches", "environment", "scene", "landscape", "street", "streets", "downtown", "skyline", "urban", "coast", "coastal", "coastline", "island", "terrain", "forest", "desert", "mountain", "park", "village", "town", "suburb", "harbor", "harbour"],
    "architecture": ["building", "house", "architecture", "room", "bridge"],
    "furniture": ["furniture", "chair", "table", "sofa", "desk", "bed"],
    "animal": ["animal", "creature", "bird", "fish", "mammal"],
    "nature": ["plant", "tree", "flower", "rock", "nature"],
    "space": ["spacecraft", "rocket", "satellite", "planet", "astronaut"],
    "electronics": ["computer", "phone", "electronics", "device", "camera"],
    "general": []
}
def get_json(url, timeout=35):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))
def tokens(s):
    # Model years are useful filters, but should not prevent a match when the
    # published mesh is named by its make/model rather than its model year.
    raw = re.findall(r"[a-z0-9]+",str(s).lower())
    # Normalize common plural forms so "cars" and "car" are comparable.
    raw = [("car" if x=="cars" else "vehicle" if x=="vehicles" else "truck" if x=="trucks" else "bus" if x=="buses" else x) for x in raw]
    return [x for x in raw if x not in STOP and len(x)>1 and not (x.isdigit() and len(x)==4)]
def searchable_text(value):
    if isinstance(value,dict):
        return " ".join(searchable_text(v) for v in value.values())
    if isinstance(value,(list,tuple)):
        return " ".join(searchable_text(v) for v in value)
    return str(value or "")
def score_asset(query, item):
    q=list(dict.fromkeys(tokens(query)))
    if not q: return 0
    # Include nested metadata/attributes too: many public asset registries put
    # their useful type labels there instead of in the top-level description.
    hay=searchable_text(item)
    found=set(tokens(hay))
    matched=[t for t in q if t in found]
    # Score the actual model identity terms, not filler or year tokens.
    return len(matched)/len(q)
RESTRICTED_ASSET_TERMS={"weapon","weapons","firearm","firearms","gun","guns","rifle","pistol","ammunition","ammo","knife","knives","sword","swords","taser","pepper","spray","explosive","explosives","drug","drugs","cannabis","marijuana","cocaine","heroin","meth","alcohol","beer","wine","liquor","vape","vaping","cigarette","cigarettes","gambling","casino","betting"}
def is_restricted_asset(item):
    text_blob=searchable_text(item).lower()
    return bool(set(re.findall(r"[a-z]+",text_blob)) & RESTRICTED_ASSET_TERMS)

def category_for(query):
    q=set(tokens(query))
    # Distinct scene types are routed before generic environments.
    if q.intersection(set(CATEGORY_TERMS["arena"])):
        return "arena"
    if q.intersection(set(CATEGORY_TERMS["environment"])):
        return "environment"
    for category, terms in CATEGORY_TERMS.items():
        if category not in ("general","environment") and q.intersection(terms): return category
    return "general"

def is_environment_asset(item, query):
    """Reject object-only matches when the request is for a complete place/scene."""
    if category_for(query) not in ("environment", "arena"):
        return True
    identity = {}
    if isinstance(item, dict):
        for key in ("title","name","tags","categories","category","categoryName","metadata"):
            if key in item:
                identity[key] = item[key]
    found=set(tokens(searchable_text(identity)))
    requested=set(tokens(query))
    place_terms={"city","cities","beach","beaches","coast","coastline","arena","arenas","stadium","stadiums"}
    scene_terms={"environment","scene","landscape","urban","coastal","island","terrain","forest","desert","mountain","village","town","skyline","downtown","suburb","harbor","harbour","park","cityscape","block","district","complex","neighborhood","neighbourhood","lagoon","arena","stadium","battleground","colosseum","demolition","derby","paintball","gamelevel","gamemap","racetrack","raceway","sportsground","sportsfield"}
    object_terms={"bus","car","truck","vehicle","dog","cat","animal","umbrella","chair","lamp","streetlight","pole","pennant","banner","sign","signpost","hut","house","building","tower","prop","item","character","person","boat","ship","fish","tree","ball","bat","stool","bench","mailbox","hydrant","planter","statue","sculpture"}
    vehicle_terms=set(CATEGORY_TERMS["vehicle"])
    if category_for(query)=="environment" and found & vehicle_terms and not requested & vehicle_terms:
        return False
    if found & scene_terms:
        return True
    # A bare city/beach listing can be an environment. A named standalone
    # prop that merely contains the word "city" or "beach" is not a scene.
    if found & object_terms:
        return False
    return bool(found & place_terms)

def _normalise_cityjson_api(payload):
    """Combine the 3DBAG CityJSONFeatures API response into one CityJSON document."""
    if not isinstance(payload,dict) or not isinstance(payload.get("metadata"),dict):
        raise RuntimeError("3DBAG API response is missing CityJSON metadata.")
    features=payload.get("features")
    if not isinstance(features,list):
        feature=payload.get("feature")
        features=[feature] if isinstance(feature,dict) else []
    if not features:
        raise RuntimeError("3DBAG API response contains no building features.")
    metadata=payload["metadata"]
    vertices=[]
    city_objects={}
    object_count=0
    for feature_index,feature in enumerate(features):
        if not isinstance(feature,dict):
            continue
        feature_vertices=feature.get("vertices")
        feature_objects=feature.get("CityObjects")
        if not isinstance(feature_vertices,list) or not isinstance(feature_objects,dict):
            continue
        offset=len(vertices)
        vertices.extend(feature_vertices)
        id_map={key:"%s_%s"%(feature_index,key) for key in feature_objects}
        for old_id,obj in feature_objects.items():
            if not isinstance(obj,dict):
                continue
            copied=json.loads(json.dumps(obj))
            for geometry in copied.get("geometry",[]) if isinstance(copied.get("geometry"),list) else []:
                if isinstance(geometry,dict) and "boundaries" in geometry:
                    def shift_indices(node):
                        if isinstance(node,list):
                            return [shift_indices(value) for value in node]
                        if isinstance(node,int) and not isinstance(node,bool):
                            return node+offset
                        return node
                    geometry["boundaries"]=shift_indices(geometry["boundaries"])
            copied["children"]=[id_map.get(child,child) for child in copied.get("children",[])]
            copied["parents"]=[id_map.get(parent,parent) for parent in copied.get("parents",[])]
            city_objects[id_map[old_id]]=copied
            object_count+=1
    if not vertices or not city_objects:
        raise RuntimeError("3DBAG API did not return supported CityJSONFeature geometry.")
    document={
        "type":"CityJSON",
        "version":str(payload.get("version") or metadata.get("version") or "2.0"),
        "metadata":metadata,
        "CityObjects":city_objects,
        "vertices":vertices
    }
    if isinstance(metadata.get("transform"),dict):
        document["transform"]=metadata["transform"]
    return document, len(features), object_count


def download(url, dest, format="glb"):
    if not url.startswith("https://"): raise RuntimeError("Model download URL must use HTTPS")
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json, model/gltf-binary, */*"})
    with urllib.request.urlopen(req,timeout=90) as r:
        final=urllib.parse.urlsplit(r.geturl())
        if final.scheme!="https": raise RuntimeError("Unsafe model download redirect")
        if format=="glb":
            data=r.read(200*1024*1024+1)
        else:
            data=r.read(100*1024*1024+1)
    if len(data)<16 or len(data)>200*1024*1024: raise RuntimeError("Model file size is outside allowed limits")
    if format=="cityjson":
        try:
            payload=json.loads(data.decode("utf-8"))
        except Exception as error:
            raise RuntimeError("Selected CityJSON source did not return valid JSON") from error
        if payload.get("type")!="CityJSON" or not isinstance(payload.get("CityObjects"),dict) or not isinstance(payload.get("vertices"),list):
            raise RuntimeError("Selected JSON file is not a valid CityJSON city model")
        output=data
    elif format=="cityjson_api":
        try:
            payload=json.loads(data.decode("utf-8"))
        except Exception as error:
            raise RuntimeError("3DBAG API did not return valid JSON") from error
        document,feature_count,object_count=_normalise_cityjson_api(payload)
        print("3DBAG CityJSONFeatures:",feature_count,"features;",object_count,"objects")
        output=json.dumps(document,separators=(",",":")).encode("utf-8")
    elif format=="glb":
        # Public asset hosts sometimes wrap the requested GLB in a ZIP
        # (often alongside thumbnails or source files). Extract the real GLB.
        if data[:4]==b"glTF":
            output=data
        elif data[:2]==b"PK":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    glb_entries=[entry for entry in archive.infolist()
                                 if not entry.is_dir() and entry.filename.lower().endswith(".glb")]
                    if not glb_entries:
                        raise RuntimeError("Selected asset returned a ZIP bundle but it contains no .glb file. Contents: "+", ".join(entry.filename for entry in archive.infolist()[:15]))
                    glb_entries.sort(key=lambda entry:(entry.file_size,entry.filename),reverse=True)
                    if glb_entries[0].file_size>200*1024*1024:
                        raise RuntimeError("Extracted GLB exceeds the 200 MiB limit")
                    output=archive.read(glb_entries[0])
            except zipfile.BadZipFile as error:
                raise RuntimeError("Selected source returned an invalid ZIP bundle") from error
            if len(output)<16 or output[:4]!=b"glTF":
                raise RuntimeError("ZIP bundle did not contain a valid binary GLB")
            print("Extracted GLB from ZIP bundle:",glb_entries[0].filename)
        else:
            preview=data[:160].decode("utf-8","replace")
            raise RuntimeError("Selected source did not return a binary GLB or ZIP bundle (content type: "+str(r.headers.get("Content-Type","unknown"))+"). Response starts: "+preview)
    else:
        raise RuntimeError("Unsupported 3D source format: "+str(format))
    Path(dest).write_bytes(output)
def flatten_items(payload):
    """Return asset records from the public 3DAssets.dev search response."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    data = payload.get("data")
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        # Some API responses wrap a result collection one level deeper.
        for key in ("assets", "results", "items"):
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        return [data]
    for key in ("assets", "results", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []

def search_3dassets(query, category):
    category_queries = {
        "vehicle": ["car","vehicle","automobile","rally","sports car","supercar"],
        "arena": ["arena","stadium","battleground","colosseum","game arena","demolition derby arena"],
        "environment": ["city","beach","environment","landscape","urban","coastal"],
        "architecture": ["building","architecture","house"],
        "furniture": ["furniture","chair","table"],
        "animal": ["animal","creature"],
        "nature": ["plant","tree","nature"],
        "space": ["spacecraft","rocket","satellite"],
        "electronics": ["electronics","computer","device"],
        "general": []
    }
    core_tokens = list(dict.fromkeys(tokens(query)))
    core_query = " ".join(core_tokens)
    # Search the full prompt, the model-name terms without year/color/filler,
    # and broader category variants so a year suffix doesn't hide the model.
    query_variants = [query]
    if core_query and core_query.lower() != query.lower():
        query_variants.append(core_query)
    if len(core_tokens) >= 3:
        query_variants.append(" ".join(core_tokens[:3]))
    query_variants.extend(core_query+" "+term for term in category_queries.get(category,[]))
    query_variants = list(dict.fromkeys(q.strip() for q in query_variants if q.strip()))
    items_by_slug={}
    for search_query in query_variants:
        url="https://3dassets.dev/api/v1/assets?"+urllib.parse.urlencode({"q":search_query,"sort":"relevance","limit":50})
        try:
            for item in flatten_items(get_json(url)):
                slug=item.get("slug") or item.get("id") or item.get("name")
                if slug: items_by_slug[str(slug)]=item
        except Exception as error:
            print("3DAssets.dev category query failed:",search_query,str(error)[:160])
    items=list(items_by_slug.values())
    candidates=[]
    for item in items:
        slug=item.get("slug") or item.get("id")
        if not slug: continue
        detail=item
        if not item.get("cdnUrl") and not item.get("downloadUrl"):
            try: detail=get_json("https://3dassets.dev/api/v1/assets/"+urllib.parse.quote(str(slug),safe=""))
            except Exception: pass
        # The API wraps individual asset records in {data: {...}}.
        if isinstance(detail,dict) and isinstance(detail.get("data"),dict):
            detail=detail["data"]
        merged={**item,**(detail if isinstance(detail,dict) else {})}
        if is_restricted_asset(merged) or not is_environment_asset(merged,query): continue
        license_info=merged.get("license",{})
        license_text=json.dumps(license_info).lower()
        # 3DAssets.dev documents every published asset as CC0 1.0. Keep this
        # source-specific rule explicit; never infer a licence for other sites.
        if license_text and "cc0" not in license_text and "public domain" not in license_text:
            continue
        file_url=merged.get("cdnUrl") or merged.get("downloadUrl") or merged.get("modelUrl")
        if not file_url: continue
        candidates.append((score_asset(query,merged),{
            "source":"3DAssets.dev","title":merged.get("title") or merged.get("name") or str(slug),
            "assetPage":merged.get("url") or "https://3dassets.dev/assets/"+str(slug),
            "downloadUrl":file_url,"license":"CC0 1.0 Universal",
            "description":merged.get("description") or merged.get("summary","")
        }))
    return candidates
def search_polyhaven(query):
    payload=get_json("https://api.polyhaven.com/assets?type=models")
    candidates=[]
    items=payload.items() if isinstance(payload,dict) else []
    for slug,meta in items:
        if not isinstance(meta,dict): continue
        merged={"slug":slug,**meta}
        if is_restricted_asset(merged) or not is_environment_asset(merged,query): continue
        score=score_asset(query,merged)
        if score<0.5: continue
        try:
            files=get_json("https://api.polyhaven.com/files/"+urllib.parse.quote(slug,safe=""))
        except Exception: continue
        urls=[]
        def walk(node):
            if isinstance(node,dict):
                url=node.get("url")
                if isinstance(url,str) and url.lower().split("?")[0].endswith(".glb"): urls.append(url)
                for value in node.values(): walk(value)
            elif isinstance(node,list):
                for value in node: walk(value)
        walk(files)
        if urls:
            candidates.append((score,{"source":"Poly Haven","title":meta.get("name",slug),
                "assetPage":"https://polyhaven.com/a/"+slug,"downloadUrl":urls[0],
                "license":"CC0 1.0 Universal","description":meta.get("description","")}))
    return candidates

def search_mint(query):
    """Search Mint's public CC0 GLB catalog; no account or API key required."""
    catalog=get_json("https://raw.githubusercontent.com/mintdotgg/free-3d-models/main/catalog.json")
    candidates=[]
    generic_vehicle_terms={"car","vehicle","automobile","truck","motorcycle","bus","sports","sport","supercar","race","racing","coupe","sedan","suv","pickup","convertible"}
    requested=set(tokens(query))
    specific=requested-generic_vehicle_terms
    for item in catalog if isinstance(catalog,list) else []:
        if not isinstance(item,dict) or is_restricted_asset(item) or not is_environment_asset(item,query): continue
        score=score_asset(query,item)
        # For a generic vehicle request, use the catalogue's explicit "cars"
        # category. Do not apply this fallback to named makes/models.
        if category_for(query)=="vehicle" and not specific and item.get("category")=="cars":
            score=max(score,0.67)
        if score < 0.5: continue
        url=item.get("glbUrl")
        if not isinstance(url,str) or not url.startswith("https://cdn.mint.gg/"):
            continue
        candidates.append((score,{"source":"Mint CC0 3D Library","title":item.get("name") or item.get("slug"),
            "assetPage":item.get("url") or "https://mint.gg/free-3d-models",
            "downloadUrl":url,"license":"CC0 1.0 Universal",
            "description":item.get("description",""),
            "style":item.get("style"),"triangles":item.get("triangles"),
            "sourceNote":"Existing catalog GLB asset; not a custom model generated for this request."}))
    return candidates


def search_3d_asset_server(query, category):
    """Search a public no-login aggregator covering many model libraries."""
    core_tokens=list(dict.fromkeys(tokens(query)))
    core_query=" ".join(core_tokens)
    variants=[query,core_query] if core_query else [query]
    if category in ("environment","arena"):
        q=set(core_tokens)
        if category=="arena":
            variants.extend(["arena environment","stadium game environment","fictional game arena","demolition derby stadium","paintball arena environment"])
        if q.intersection({"city","cities","urban","downtown","skyline"}):
            variants.append("city environment")
        if q.intersection({"beach","beaches","coast","coastal","coastline"}):
            variants.append("beach environment")
        if q.intersection({"landscape","terrain","island","forest","desert","mountain"}):
            variants.append("landscape environment")
    variants=list(dict.fromkeys(v.strip() for v in variants if v.strip()))
    assets_by_id={}
    for variant in variants[:4]:
        url="https://3d.shep.bot/v1/search?"+urllib.parse.urlencode({
            "q":variant,"type":"model","free":"true","downloadable":"true","limit":40
        })
        try:
            payload=get_json(url,timeout=18)
            for item in payload.get("results",[]) if isinstance(payload,dict) else []:
                if isinstance(item,dict) and item.get("id"):
                    assets_by_id[item["id"]]=item
        except Exception as error:
            print("3D Asset Server search failed:",variant,str(error)[:180])
    ranked=[]
    for item in assets_by_id.values():
        if item.get("type")!="model" or item.get("downloadable") is not True or is_restricted_asset(item):
            continue
        if (item.get("price") or {}).get("free") is not True:
            continue
        license_info=item.get("license") or {}
        license_name=str(license_info.get("name","")).strip()
        license_key=re.sub(r"[\s_]+","-",license_name.lower())
        cc0=license_key.startswith("cc0")
        cc_by=("cc-by" in license_key or "creativecommonsattribution" in license_key)
        if not (cc0 or cc_by) or license_info.get("commercialUse") is False:
            continue
        if cc_by and license_info.get("commercialUse") is not True:
            continue
        identity={"title":item.get("title",""),"tags":item.get("tags",[]),"categories":item.get("categories",[])}
        identity_tokens=set(tokens(searchable_text(identity)))
        requested=set(core_tokens)
        matched=requested & identity_tokens
        if not matched or not is_environment_asset(identity,query):
            continue
        coverage=len(matched)/max(1,len(requested))
        remote_score=float(item.get("score") or 0)
        # Semantic rank is used only after a requested identity term appears in title/tags.
        score=max(coverage,min(1.0,remote_score*0.82))
        ranked.append((score,item))
    ranked.sort(key=lambda pair:pair[0],reverse=True)
    candidates=[]
    for score,item in ranked[:6]:
        asset_id=str(item["id"])
        detail_url="https://3d.shep.bot/v1/assets/"+urllib.parse.quote(asset_id,safe=":")
        try:
            detail=get_json(detail_url,timeout=18)
        except Exception as error:
            print("3D Asset Server details unavailable:",asset_id,str(error)[:140])
            continue
        if not isinstance(detail,dict) or is_restricted_asset(detail):
            continue
        license_info=detail.get("license") or item.get("license") or {}
        license_name=str(license_info.get("name","")).strip()
        license_key=re.sub(r"[\s_]+","-",license_name.lower())
        cc0=license_key.startswith("cc0")
        cc_by=("cc-by" in license_key or "creativecommonsattribution" in license_key)
        if not (cc0 or cc_by) or license_info.get("commercialUse") is False:
            continue
        files=detail.get("files") or []
        glb_files=[file for file in files if isinstance(file,dict)
                   and str(file.get("format","")).lower()=="glb"
                   and not file.get("requiresAuth",False)]
        if not glb_files:
            continue
        download_url="https://3d.shep.bot/v1/assets/"+urllib.parse.quote(asset_id,safe=":")+"/download?format=glb"
        provider=str(detail.get("provider") or item.get("provider") or "Public library")
        attribution=" (attribution required)" if license_info.get("attributionRequired") else ""
        candidates.append((score,{
            "source":"3D Asset Server / "+provider,
            "title":detail.get("title") or item.get("title") or asset_id,
            "assetPage":detail.get("url") or item.get("url") or "https://3d.shep.bot/search",
            "downloadUrl":download_url,
            "license":license_name+attribution,
            "author":detail.get("author") or item.get("author"),
            "description":detail.get("description") or item.get("description",""),
            "sourceProvider":provider,
            "attributionRequired":bool(license_info.get("attributionRequired")),
            "sourceNote":"Searched through the public 3D Asset Server; original source geometry is downloaded."
        }))
    return candidates

def search_open_source_registry(query, category):
    """Search a public registry whose project-level licence and asset URLs are explicit."""
    projects=get_json("https://raw.githubusercontent.com/ToxSam/open-source-3D-assets/main/data/projects.json")
    if not isinstance(projects,list): return []
    category_terms={
        "vehicle":["vehicle","transport","transit","aircraft","automotive","car","rally"],
        "arena":["arena","stadium","battleground","game level","colosseum","paintball"],
        "environment":["environment","city","urban","landscape","coast","beach","terrain","village","town"],
        "architecture":["architecture","building","house"],
        "furniture":["furniture","interior","room"],
        "animal":["animal","creature","nature"],
        "nature":["nature","landscape","plant"],
        "space":["space","lunar","planet"],
        "electronics":["computer","technology","electronics"],
        "general":[]
    }
    q=set(tokens(query))
    ranked=[]
    for project in projects:
        if not isinstance(project,dict) or not project.get("is_public"): continue
        if str(project.get("license","")).strip().lower() not in ("cc0","cc0 1.0","cc0-1.0","cc0 1.0 universal"):
            continue
        text_blob=(str(project.get("name",""))+" "+str(project.get("description",""))).lower()
        p_tokens=set(tokens(text_blob))
        score=(len(q & p_tokens)/len(q)) if q else 0
        if any(term in text_blob for term in category_terms.get(category,[])):
            score += 0.25
        # Vehicle collections often describe themselves as transit, transport,
        # or futuristic systems rather than explicitly saying "vehicle".
        if category=="vehicle" and any(term in text_blob for term in ("transit","transport","automotive","car","vehicle")):
            score += 0.35
        ranked.append((score,project))
    ranked.sort(key=lambda pair:pair[0],reverse=True)
    candidates=[]
    for _,project in ranked[:40]:
        path=project.get("asset_data_file")
        if not isinstance(path,str) or not path.startswith("assets/") or ".." in path:
            continue
        url="https://raw.githubusercontent.com/ToxSam/open-source-3D-assets/main/data/"+urllib.parse.quote(path,safe="/")
        try: assets=get_json(url)
        except Exception as error:
            print("Open-source registry collection unavailable:",project.get("name"),str(error)[:160])
            continue
        if not isinstance(assets,list): continue
        for item in assets:
            if not isinstance(item,dict) or not item.get("is_public") or item.get("is_draft"): continue
            if str(item.get("format","")).lower()!="glb": continue
            item_text=(str(item.get("name",""))+" "+str(item.get("description",""))).lower()
            if any(term in item_text for term in ("weapon","firearm","knife","self-defense")): continue
            file_url=item.get("model_file_url")
            if not isinstance(file_url,str) or not file_url.startswith("https://raw.githubusercontent.com/"): continue
            if str(project.get("license","")).strip().lower() not in ("cc0","cc0 1.0","cc0-1.0","cc0 1.0 universal"): continue
            searchable={**item,"project":project.get("name"),"project_description":project.get("description")}
            if is_restricted_asset(searchable) or not is_environment_asset(searchable,query): continue
            score=score_asset(query,searchable)
            if score < 0.5: continue
            candidates.append((score,{"source":"Open Source 3D Asset Registry","title":item.get("name") or item.get("id"),
                "assetPage":project.get("github_url") or "https://github.com/ToxSam/open-source-3D-assets",
                "downloadUrl":file_url,"license":"CC0 (collection-level licence verified)",
                "description":item.get("description",""),"collection":project.get("name")}))
    return candidates

def search_smithsonian(query):
    url="https://3d-api.si.edu/api/v1.0/content/file/search?"+urllib.parse.urlencode({"q":query})
    payload=get_json(url)
    found=[]
    def walk(node, context=""):
        if isinstance(node,dict):
            merged={**node}
            for value in node.values(): walk(value,context)
            title=" ".join(str(merged.get(k,"")) for k in ("title","name","description","id"))
            for key,value in node.items():
                if isinstance(value,str) and value.startswith("https://") and value.lower().split("?")[0].endswith(".glb"):
                    found.append((score_asset(query,{"title":title,"description":context}),{
                        "source":"Smithsonian 3D","title":title.strip() or "Smithsonian 3D model",
                        "assetPage":"https://3d.si.edu/","downloadUrl":value,
                        "license":"Smithsonian Open Access (CC0 media only)",
                        "description":context[:500]}))
        elif isinstance(node,list):
            for value in node: walk(value,context)
    walk(payload)
    return found
def search_nasa(query, category):
    if category not in ("space","vehicle","general","electronics"): return []
    tree=get_json("https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/master?recursive=1")
    candidates=[]
    for node in tree.get("tree",[]):
        path=node.get("path","")
        if not path.lower().endswith(".glb"): continue
        if not path.startswith("3D Models/"): continue
        title=Path(path).stem.replace("_"," ").replace("-"," ")
        score=score_asset(query,{"title":title,"path":path})
        if score < 0.5: continue
        candidates.append((score,{"source":"NASA 3D Resources","title":title,
            "assetPage":"https://github.com/nasa/NASA-3D-Resources/tree/master/"+urllib.parse.quote(str(Path(path).parent)),
            "downloadUrl":"https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/"+urllib.parse.quote(path),
            "license":"NASA public-use terms; verify NASA usage guidelines",
            "description":"NASA 3D Resources repository model"}))
    return candidates

def search_three_ws(query, category):
    """Search three.ws' public object-only GLB catalogue; objects are CC0 or CC-BY."""
    if category in ("environment", "arena"):
        return []
    payload=get_json("https://three.ws/api/objects/library?limit=1000", timeout=25)
    items=payload.get("objects",[]) if isinstance(payload,dict) else []
    print("three.ws object manifest entries:",len(items),"of",payload.get("total") if isinstance(payload,dict) else "unknown")
    candidates=[]
    stats={"restricted":0,"license":0,"attribution":0,"match":0,"url":0}
    for item in items:
        if not isinstance(item,dict) or is_restricted_asset(item):
            stats["restricted"]+=1
            continue
        license_name=str(item.get("license","")).strip()
        license_key=re.sub(r"[ _]+","-",license_name.lower())
        if license_key not in ("cc0","cc-by-4.0"):
            stats["license"]+=1
            continue
        attribution=str(item.get("attribution","")).strip()
        if license_key=="cc-by-4.0" and not attribution:
            stats["attribution"]+=1
            continue
        identity={"title":item.get("label",""),"name":item.get("name",""),
                  "categories":item.get("categories",[]),"tags":item.get("tags",[])}
        score=score_asset(query,identity)
        if score < 0.5:
            stats["match"]+=1
            continue
        file_url=item.get("url")
        parsed=urllib.parse.urlsplit(str(file_url or ""))
        host=(parsed.hostname or "").lower()
        # The catalogue currently serves its published GLBs from its own
        # three.ws domain or its documented public Cloudflare R2 CDN.
        trusted_host=host.endswith("three.ws") or host.endswith(".r2.dev") or host.endswith(".r2.cloudflarestorage.com")
        if parsed.scheme!="https" or not trusted_host or not parsed.path.lower().endswith(".glb"):
            stats["url"]+=1
            continue
        candidates.append((score,{
            "source":"three.ws CC0 Object Library",
            "title":item.get("label") or item.get("name") or "Public 3D object",
            "assetPage":"https://three.ws/objects",
            "downloadUrl":file_url,
            "license":license_name,
            "attribution":attribution,
            "sourceProvider":item.get("source",""),
            "description":"Public GLB object from the three.ws object library.",
            "format":"glb"
        }))
    print("three.ws filter counts:",json.dumps(stats))
    return candidates



def is_arena_specific_asset(item):
    """Only accept assets explicitly described as a complete arena/game map."""
    if not isinstance(item, dict):
        return False
    # Deliberately inspect descriptive identity fields only; source notes and
    # generic words such as "environment" must never turn a room into an arena.
    identity = " ".join(str(item.get(key, "")) for key in (
        "title", "name", "description", "collection", "category",
        "categories", "tags", "assetKind"
    )).lower()
    words = set(re.findall(r"[a-z0-9]+", identity))
    phrases = (
        "battle arena", "game arena", "arena environment", "arena map",
        "arena level", "combat arena", "demolition derby", "paintball arena",
        "laser tag arena", "battleground", "battlefield map",
        "colosseum", "stadium", "arena"
    )
    return any(phrase in identity for phrase in phrases) or bool(
        words.intersection({"battleground", "colosseum", "stadium"})
    )


def search_arena_sources(query, category):
    """Search public libraries for complete fictional game arenas and stadium environments."""
    if category != "arena":
        return []
    # Broaden short requests to full-environment terms; providers still return
    # their original downloadable mesh and the normal licence checks apply.
    variants = [
        "arena", "stadium", "game arena", "fictional battle arena",
        "demolition derby arena", "paintball arena", "colosseum game environment"
    ]
    candidates = []
    # This provider aggregates many public model libraries and filters to
    # downloadable assets with an explicit CC0/CC-BY licence.
    for variant in variants:
        try:
            candidates.extend(search_3d_asset_server(variant, "arena"))
        except Exception as error:
            print("Arena asset search variant unavailable:", variant, str(error)[:160])
    # Deduplicate the same source asset returned for multiple broad queries.
    unique = {}
    for score, item in candidates:
        key = (item.get("source"), item.get("downloadUrl"))
        if key not in unique or score > unique[key][0]:
            unique[key] = (score, item)
    ranked = list(unique.values())
    # Prefer assets explicitly identified as whole scenes, arenas or stadiums.
    for score, item in ranked:
        identity = tokens(" ".join(str(item.get(k, "")) for k in ("title", "description", "collection")))
        if set(identity) & {"arena", "stadium", "battleground", "colosseum", "environment", "scene", "map"}:
            item["assetKind"] = "arena_environment"
            item["sourceNote"] = "Original downloadable arena/stadium environment mesh; licence and attribution are shown with the result."
    return ranked


def search_rally_car_pack(query, category):
    """Search 89 individually downloadable CC0 rally/street cars from a public GitHub pack."""
    if category!="vehicle":
        return []
    api="https://api.github.com/repos/kayquer/rally-cars-low-poly-3d-models/git/trees/main?recursive=1"
    tree=get_json(api,timeout=45)
    candidates=[]
    for node in tree.get("tree",[]) if isinstance(tree,dict) else []:
        path=node.get("path","")
        if not path.startswith("models/") or not path.lower().endswith(".glb"):
            continue
        title=Path(path).stem.replace("_"," ").replace("-"," ")
        score=score_asset(query,{"title":title,"path":path})
        generic={"car","cars","vehicle","vehicles","rally","racing","racecar","automobile"}
        requested=set(tokens(query))
        if not (requested-generic):
            score=max(score,0.67)
        elif requested & {"rally","racing"} and set(tokens(title)) & {"rally","street"}:
            score=max(score,0.67)
        if score<0.5:
            continue
        candidates.append((score,{
            "source":"Rally Cars Low Poly — 89-car CC0 pack",
            "title":title.title(),
            "assetPage":"https://github.com/kayquer/rally-cars-low-poly-3d-models/tree/main/"+path,
            "downloadUrl":"https://raw.githubusercontent.com/kayquer/rally-cars-low-poly-3d-models/main/"+urllib.parse.quote(path,safe="/"),
            "license":"CC0 1.0 Universal",
            "description":"Fictional rally and street car GLB with separate wheels and opening body parts.",
            "style":"low-poly",
            "sourceNote":"Public CC0 pack. These are fictional cars, not real manufacturer replicas."
        }))
    return candidates


def search_3dbag_cityjson(query, category):
    """Use a real CityJSON building tile only for generic city-building requests."""
    if category != "environment":
        return []
    requested=set(tokens(query))
    generic_city_terms={
        "city","cities","cityscape","urban","scene","town","downtown",
        "cityblock","cityblocks","building","buildings","neighborhood",
        "neighbourhood","architecture"
    }
    # The 3DBAG API covers the Netherlands. These city-centre windows are
    # small district samples, not complete city downloads.
    if not requested:
        return []
    city_windows={
        "delft":(85000.0,446700.034,85300.011,447000.0),
        "amsterdam":(120850.0,486850.0,121150.0,487150.0),
        "rotterdam":(92200.0,436350.0,92500.0,436650.0),
        "the hague":(79600.0,454850.0,79900.0,455150.0),
        "utrecht":(135850.0,455150.0,136150.0,455450.0)
    }
    selected_city=None
    for city_name in city_windows:
        if city_name in query.lower():
            selected_city=city_name
            break
    generic_city_terms.update({"amsterdam","rotterdam","hague","utrecht","netherlands","delft"})
    city_request=bool(requested & {"city","cities","cityscape","urban","town","downtown","cityblock","cityblocks"})
    if not city_request and selected_city is None:
        return []
    if requested - generic_city_terms:
        return []
    if selected_city is None:
        selected_city="delft"
    x1,y1,x2,y2=city_windows[selected_city]
    api_url="https://api.3dbag.nl/collections/pand/items?"+urllib.parse.urlencode({
        "bbox":"%.3f,%.3f,%.3f,%.3f"%(x1,y1,x2,y2),
        "limit":"100"
    })
    city_label=selected_city.title()
    return [(0.67,{
        "source":"3DBAG / TU Delft CityJSON API",
        "title":city_label+" — 300 m 3D building district sample",
        "assetPage":"https://3dbag.nl/en/download",
        "downloadUrl":api_url,
        "license":"CC BY 4.0",
        "attribution":"© 3DBAG by tudelft3d and 3DGI. https://creativecommons.org/licenses/by/4.0/ ; source: https://docs.3dbag.nl/en/copyright/",
        "description":"A 300-metre district sample of real 3D building geometry from "+city_label+", Netherlands.",
        "format":"cityjson_api",
        "sourceNote":"Downloaded as CityJSONFeatures from the official 3DBAG API and converted to editable CityJSON meshes. This is a district sample, not the entire city."
    })]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--request",required=True)
    p.add_argument("--output",default="/tmp/cornerbot-model-source.json")
    p.add_argument("--model",default="/tmp/cornerbot-source-model.glb")
    args=p.parse_args()
    query=args.request.strip()
    category=category_for(query)
    restricted_terms={"weapon","weapons","firearm","firearms","gun","guns","rifle","pistol","ammunition","ammo","knife","knives","sword","swords","taser","pepper","spray","explosive","explosives","drug","drugs","cannabis","marijuana","cocaine","heroin","meth","alcohol","beer","wine","liquor","vape","vaping","cigarette","cigarettes","gambling","casino","betting"}
    requested_terms=set(re.findall(r"[a-z]+",query.lower()))
    if requested_terms & restricted_terms:
        raise SystemExit("This model category is not supported.")
    print("Model search category:",category)
    print("Searching public no-login model libraries:", category)
    results=[]
    # Only enable sources whose individual downloadable assets and licences
    # are verified. Smithsonian's current recursive URL walker can mistake
    # generic site/API GLB links for model records; NASA usage terms also
    # require per-asset review rather than being assumed CC0/open-licensed.
    providers = [
        ("Arena-ready public model sources",lambda:search_arena_sources(query,category)),
        ("3DAssets.dev",lambda:search_3dassets(query,category)),
        ("Poly Haven",lambda:search_polyhaven(query)),
        ("Mint CC0 3D Library",lambda:search_mint(query)),
        ("Open Source 3D Asset Registry",lambda:search_open_source_registry(query,category)),
        ("3D Asset Server (28+ public libraries)",lambda:search_3d_asset_server(query,category)),
        ("three.ws CC0 Object Library",lambda:search_three_ws(query,category)),
        ("NASA 3D Resources",lambda:search_nasa(query,category)),
        ("Rally Cars 89-pack",lambda:search_rally_car_pack(query,category)),
        ("3DBAG CityJSON",lambda:search_3dbag_cityjson(query,category))
    ]
    for name,fn in providers:
        try:
            found=fn()
            print(name,"candidates:",len(found))
            results.extend(found)
        except Exception as e:
            print(name,"search unavailable:",str(e)[:250])
    if category == "arena":
        before = len(results)
        results = [(score, item) for score, item in results if is_arena_specific_asset(item)]
        print("Arena relevance filter:", before, "candidates ->", len(results), "explicit arena/game-map assets")
        # A previous generic room/platform must not become a silent fallback.
        unique = {}
        for score, item in results:
            key = item.get("downloadUrl")
            if key and (key not in unique or score > unique[key][0]):
                unique[key] = (score, item)
        results = list(unique.values())
    results.sort(key=lambda x:x[0],reverse=True)
    print("Top model candidates:")
    for candidate_score,candidate in results[:12]:
        print(" -",round(candidate_score,3),candidate.get("title"),"|",candidate.get("source"),"|",candidate.get("assetPage"))
    # Require a meaningful identity match. Never substitute a vaguely related asset.
    if not results or results[0][0] < 0.67:
        best = results[0][1].get("title") if results else "none"
        best_score = round(results[0][0],3) if results else 0
        raise SystemExit("No sufficiently close, openly licensed downloadable 3D model was found (best candidate: %s, match %.3f). No generated substitute was created." % (best,best_score))
    score,selected=results[0]
    print("Selected:",selected["title"],"from",selected["source"],"match score",round(score,3))
    model_format=selected.get("format","glb")
    download(selected["downloadUrl"],args.model,model_format)
    if model_format=="cityjson_api":
        selected["sourceFormat"]=model_format
        model_format="cityjson"
    selected.update({"matchScore":round(score,3),"category":category,"localPath":args.model,"format":model_format})
    Path(args.output).write_text(json.dumps(selected,indent=2),encoding="utf-8")
    print("Downloaded original",model_format,"source:",args.model)
if __name__=="__main__": main()
