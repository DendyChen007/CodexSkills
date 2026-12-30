# AI Studio SketchUp compatibility smoke test. Load in a NEW EMPTY model only.
# Run in the SketchUp Ruby console: load 'D:/AI-Design-Studio/adapters/sketchup-smoke.rb'
module AIStudioSmoke
  def self.run
    model = Sketchup.active_model
    if model.entities.length != 0
      puts 'Test stopped: use an empty new model.'
      return
    end
    model.start_operation('AI Studio Smoke Test', true)
    begin
      group = model.entities.add_group
      group.name = 'AI Studio Test Cube (not construction geometry)'
      points = [[0, 0, 0], [1000.mm, 0, 0], [1000.mm, 1000.mm, 0], [0, 1000.mm, 0]]
      face = group.entities.add_face(points)
      raise 'Face creation failed' unless face
      face.reverse! if face.normal.z < 0
      face.pushpull(1000.mm)
      model.commit_operation
      puts 'Test cube created. Inspect and save manually to a test file.'
    rescue Exception => e
      model.abort_operation
      raise e
    end
  end
end
AIStudioSmoke.run
