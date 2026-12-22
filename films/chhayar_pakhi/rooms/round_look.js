const views = [
  {label:"Door corner", location:[0.35,0.35,2.05], target:[3.6,3.2,0.6], lens:18},
  {label:"Kitchen", location:[1.9,2.3,1.45], target:[3.2,3.45,0.95], lens:30},
  {label:"Hob", location:[2.9,2.45,1.75], target:[2.95,3.3,0.9], lens:35},
  {label:"Desk", location:[3.0,1.6,1.2], target:[3.95,1.95,0.85], lens:40},
  {label:"Bed", location:[1.0,2.3,1.3], target:[1.29,3.35,0.82], lens:45},
  {label:"Top", location:[2.1,-2.2,5.2], target:[2.1,2.0,0.3], lens:28},
];
const sheet = await ba.render.contact_sheet({path:"room_sheet.png", cols:3, preset:"workbench", views, tile_width:480, tile_height:360});
const lint = await ba.scene.lint({frames:"1:1", step:1});
const inspect = await ba.scene.inspect({name_prefix:"room", include_bounds:true});
return {sheet, lint, inspect};
