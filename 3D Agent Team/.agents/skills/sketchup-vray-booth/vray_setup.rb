# Live SketchUp + V-Ray step for the SketchUp trial combination (team skill helper, 2026-11-30).
#
# Loaded inside the running SketchUp through the `sketchup` MCP (eval_ruby):
#   load "C:/Users/YOUR-NAME/Desktop/agent-teams/3D Agent Team/.agents/skills/sketchup-vray-booth/vray_setup.rb"
#   ClaudeBooth.open("<.skp>")                       # refuses if the current model has unsaved changes
#   ClaudeBooth.setup(stage: "pale", width: 1600, aspect: "4:3")   # V-Ray materials, studio, exposure, output
#   ClaudeBooth.view("Hero")                         # then call the MCP tool vray_render(output_path=...)
#   ClaudeBooth.diff("<concept.json>")               # elements moved/resized live vs the spec
# Every method returns a JSON string.
#
# V-Ray 7.2 lessons built in: set UI twins (reflect_glossiness_float, diffuse_color, metalness_float);
# settings plugins are saved into the model before rendering (VRay::Settings#export) or the renderer
# ignores them; V-Ray renders the current view, so view() is called right before each render.
require "json"

module ClaudeBooth
  MM = 25.4

  def self.scene; VRay::Context.active.scene; end

  def self.has?(p, k)
    v = (p[k] rescue nil)
    !(v.nil? || (v.is_a?(Array) && v.empty?))
  end

  def self.put(p, k, v)
    return false unless p && has?(p, k)
    cur = p[k]
    v = VRay::Color.new(*v[0, 3].map(&:to_f)) if v.is_a?(Array) && cur.is_a?(VRay::Color)
    v = VRay::AColor.new(*(v.map(&:to_f) + [1.0])[0, 4]) if v.is_a?(Array) && cur.is_a?(VRay::AColor)
    v = v.to_f if v.is_a?(Numeric) && cur.is_a?(Float)
    p[k] = v
    true
  end

  def self.lin(c)
    s = c / 255.0
    s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055)**2.4
  end

  # The V-Ray BRDF of a SketchUp material, converting it first when needed. The BRDF's own name varies
  # ("/X/VRay Mtl" or "/X/BRDFVRayMtl"), so follow the material plugin's brdf link instead of guessing.
  def self.brdf(mat)
    sc = scene
    top = sc["/#{mat.name}"]
    if top.nil? || top.serialize.to_s.include?('"class":"_HostMaterial"')
      VRay::MaterialSync.convert_to_vray(mat)
      top = sc["/#{mat.name}"]
    end
    return nil unless top
    link = (top[:brdf] rescue nil)
    return link if link.is_a?(VRay::Scene::Plugin)
    name = link.is_a?(String) && !link.empty? ? link : top.serialize.to_s[/"brdf":"([^"]+)"/, 1]
    name && sc[name]
  end

  def self.persist(model = Sketchup.active_model)
    model.start_operation("Booth: save V-Ray settings", true)
    st = (VRay::Settings.find(model) rescue nil) || (VRay::Settings.load(model) rescue nil)
    st.export(scene) if st
    model.set_attribute("ClaudeBridge", "touch", Time.now.to_f)
    model.commit_operation
  end

  # Open a booth .skp. SketchUp on Windows holds one model, so the current one is closed first.
  def self.open(path, discard: false)
    m = Sketchup.active_model
    raise "File not found: #{path}" unless File.exist?(path)
    if m && m.modified? && !discard
      return { ok: false, reason: "The open model '#{m.title}' has unsaved changes. Ask Nina to save or " \
                                  "discard it, then call open(path, discard: true) only on her word." }.to_json
    end
    m.close(true) if m && discard
    ok = Sketchup.open_file(path)
    { ok: !!ok, model: Sketchup.active_model.path, title: Sketchup.active_model.title }.to_json
  end

  # Turn the builder's "booth_render" hints into V-Ray materials and set the studio stage.
  # Store the right lens in every saved perspective scene, so Nina can click a scene tab and render
  # with the Blender-matching framing (V-Ray keeps the scene's vertical angle for the output aspect).
  def self.scenes_lens(lens_mm)
    m = Sketchup.active_model
    v = m.active_view
    out = scene["/SettingsOutput"]
    aspect = out ? out[:img_width].to_f / [out[:img_height].to_f, 1].max : 4.0 / 3
    fov = 2 * Math.atan(18.0 / lens_mm.to_f / aspect) * 180 / Math::PI
    done = []
    m.pages.each do |pg|
      pc = pg.camera
      next unless pc.perspective?
      v.camera = Sketchup::Camera.new(pc.eye, pc.target, pc.up, true, fov)
      pg.update(1)                                   # 1 = camera only
      done << pg.name
    end
    first = m.pages["Hero"] || m.pages.first
    if first
      m.pages.selected_page = first
      v.camera = first.camera
    end
    { scenes: done, vertical_fov: fov.round(2) }
  end

  def self.setup(stage: "pale", width: 1600, aspect: "4:3", lens_mm: nil)
    model = Sketchup.active_model
    sc = scene
    done, skipped = [], []
    model.materials.to_a.each do |mat|
      h = mat.attribute_dictionary("booth_render")
      next unless h
      b = brdf(mat)
      unless b
        skipped << mat.name
        next
      end
      rough, metal = h["roughness"].to_f, h["metallic"].to_f
      coat, emit = h["coat"].to_f, h["emit"].to_f
      base = [mat.color.red, mat.color.green, mat.color.blue].map { |c| lin(c) }
      sc.change do
        put(b, :option_use_roughness, true)
        %i[reflect_glossiness_float reflect_glossiness].each { |k| put(b, k, rough) }
        %i[metalness_float metalness].each { |k| put(b, k, metal) }
        %i[reflect_color reflect].each { |k| put(b, k, [1.0, 1.0, 1.0]) }   # fresnel keeps dielectrics subtle
        put(b, :fresnel, true)
        %i[diffuse_color diffuse].each { |k| put(b, k, base) }
        if coat > 0
          %i[coat_amount_float coat_amount].each { |k| put(b, k, coat) }
          %i[coat_glossiness_float coat_glossiness].each { |k| put(b, k, 0.95) }
        end
        if emit > 0
          glow = base.map { |c| c * [emit / 4.0, 8.0].min }
          %i[self_illumination_color self_illumination].each { |k| put(b, k, glow) }
          put(b, :self_illumination_gi, true)
        end
      end
      done << mat.name
    end

    env, cam, sun = sc["/SettingsEnvironment"], sc["/CameraPhysical"], sc["/SunLight"]
    out = sc["/SettingsOutput"]
    bg, gi = stage == "dark" ? [0.02, 0.18] : [0.78, 0.85]
    aw, ah = aspect.to_s.split(":").map(&:to_f)
    aw, ah = 4.0, 3.0 unless aw && ah && aw > 0 && ah > 0
    sc.change do
      %i[bg_tex_tex_on gi_tex_tex_on reflect_tex_tex_on refract_tex_tex_on].each { |k| put(env, k, false) }
      %i[bg_color bg_tex_color].each { |k| put(env, k, [bg] * 3) }
      %i[gi_color gi_tex_color reflect_tex_color refract_tex_color].each { |k| put(env, k, [gi] * 3) }
      put(sun, :enabled, false)                 # soft studio light; emissive parts carry the glow
      put(cam, :exposure, false)                # environment and glow values render as set
      put(out, :img_width, width.to_i)
      put(out, :img_height, (width.to_f * ah / aw).round)
    end
    persist(model)
    lens = lens_mm ? scenes_lens(lens_mm) : nil
    { ok: true, vray_materials: done.size, skipped: skipped, stage: stage,
      resolution: [width.to_i, (width.to_f * ah / aw).round], scenes: model.pages.map(&:name), lens: lens }.to_json
  end

  # Make a saved scene (Hero, Front, Top) the current view. V-Ray keeps SketchUp's VERTICAL field of view
  # and builds the output frame (SettingsOutput width/height) around it, whatever the window shape. With
  # lens_mm (spec render.lens_mm, 36 mm film width across the image, as in Blender) the vertical angle is
  # computed for the output aspect so the framing matches the Blender concept camera.
  def self.view(name, lens_mm: nil)
    m = Sketchup.active_model
    v = m.active_view
    page = m.pages[name]
    return { ok: false, reason: "No scene named #{name}", scenes: m.pages.map(&:name) }.to_json unless page
    pc = page.camera
    out = scene["/SettingsOutput"]
    aspect = out ? out[:img_width].to_f / [out[:img_height].to_f, 1].max : 4.0 / 3
    m.pages.selected_page = page rescue nil
    if pc.perspective?
      fov = lens_mm ? 2 * Math.atan(18.0 / lens_mm.to_f / aspect) * 180 / Math::PI : pc.fov
      cam = Sketchup::Camera.new(pc.eye, pc.target, pc.up, true, fov)
    else
      cam = Sketchup::Camera.new(pc.eye, pc.target, pc.up, false)
      cam.height = pc.height
    end
    v.camera = cam
    v.refresh
    c = v.camera
    h = c.perspective? ? (2 * Math.atan(Math.tan(c.fov * Math::PI / 360) * aspect) * 180 / Math::PI).round(2) : nil
    { ok: true, view: name, eye_mm: c.eye.to_a.map { |x| (x * MM).round }, vertical_fov: c.fov.round(2),
      horizontal_fov_in_render: h, output_aspect: aspect.round(3) }.to_json
  end

  # Size guide (stage 2): save a scene's view as a plain SketchUp image (no V-Ray needed, about 1 s).
  # Lens follows the 36 mm film-width rule used everywhere else; never overwrites.
  def self.export_view(name, path, width: 1448, aspect: "4:3", lens_mm: 28)
    return { ok: false, reason: "#{path} already exists" }.to_json if File.exist?(path)
    m = Sketchup.active_model
    page = m.pages[name]
    return { ok: false, reason: "No scene named #{name}", scenes: m.pages.map(&:name) }.to_json unless page
    aw, ah = aspect.to_s.split(":").map(&:to_f)
    ar = aw / ah
    pc = page.camera
    fov = 2 * Math.atan(18.0 / lens_mm.to_f / ar) * 180 / Math::PI
    cam = Sketchup::Camera.new(pc.eye, pc.target, pc.up, true, fov)
    cam.aspect_ratio = ar
    m.active_view.camera = cam
    ok = m.active_view.write_image(filename: path, width: width.to_i, height: (width.to_f / ar).round,
                                   antialias: true, transparent: false)
    { ok: !!ok, file: path, size: [width.to_i, (width.to_f / ar).round], vertical_fov: fov.round(2) }.to_json
  end

  # Elements whose live bounding box differs from the spec by more than tol_mm: the live adjustments
  # that must go back to Design/Planner so the spec stays authoritative.
  def self.diff(spec_path, tol_mm: 2.0)
    spec = JSON.parse(File.read(spec_path, encoding: "UTF-8"))
    want = {}
    spec["elements"].each { |e| want[e["id"]] = e }
    live, changed, missing = {}, [], []
    walk = lambda do |ents, tr|
      ents.grep(Sketchup::Group).each do |g|
        t = tr * g.transformation
        pts = g.entities.grep(Sketchup::Face).flat_map { |f| f.vertices.map { |v| t * v.position } }
        live[g.name] = [pts.map(&:x).min * MM, pts.map(&:y).min * MM, pts.map(&:z).min * MM,
                        pts.map(&:x).max * MM, pts.map(&:y).max * MM, pts.map(&:z).max * MM] unless pts.empty?
        walk.call(g.entities, t)
      end
    end
    walk.call(Sketchup.active_model.entities, Geom::Transformation.new)
    want.each_key do |id|
      unless live[id]
        missing << id
        next
      end
      e = want[id]
      exp = e["expected_bbox_mm"]
      if exp.nil? && (e["rot"].to_f == 0 && e["tilt"].to_f == 0 && !e["parent_id"])
        exp = [e["x"], e["y"], e["z"], e["x"].to_f + e["w"].to_f, e["y"].to_f + e["d"].to_f, e["z"].to_f + e["h"].to_f].map(&:to_f)
      end
      next unless exp
      delta = live[id].zip(exp).map { |a, b| (a - b).round(1) }
      changed << { id: id, live_bbox_mm: live[id].map { |v| v.round(1) }, spec_bbox_mm: exp, delta_mm: delta } if delta.any? { |d| d.abs > tol_mm }
    end
    extra = live.keys - want.keys - (spec["assemblies"] || []).map { |a| a["id"] }
    { ok: true, compared: want.size, changed: changed, missing_in_model: missing, not_in_spec: extra,
      note: "Rotated, tilted or parented elements without expected_bbox_mm are not compared." }.to_json
  end
end
