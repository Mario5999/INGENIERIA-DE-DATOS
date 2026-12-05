db.getCollectionInfos()
  .filter((collection) => ["materiales", "actividades", "entregas"].includes(collection.name))
  .forEach((collection) => printjson({
    name: collection.name,
    validationLevel: collection.options.validationLevel,
    validationAction: collection.options.validationAction,
    validator: collection.options.validator
  }));
